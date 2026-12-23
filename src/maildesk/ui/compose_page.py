"""Compose: choose people, write or load a template, preview, test and send."""

from __future__ import annotations

import random
from copy import deepcopy
from dataclasses import dataclass, replace
from time import time
from datetime import datetime
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QSpinBox
from collections import Counter
from PySide6.QtWidgets import QCheckBox, QListWidget, QListWidgetItem
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QInputDialog, QLineEdit, QScrollArea, QVBoxLayout, QWidget

from ..compose import ComposeError, load_attachments
from ..contacts import Contact, contacts_from_text
from ..library import Library
from ..render import unknown_fields
from ..sender import Job
from ..templates import Template, TemplateError
from .dialogs import PreviewDialog, SendDialog
from .i18n import t
from .widgets import MessageEditor, ask, button, card, label, page_header, row, warn


@dataclass
class Schedule:
    job: Job
    batches: dict
    group: dict
    interval: int
    remaining: int
    due: float = 0


class ComposePage(QWidget):
    sent = Signal()
    open_settings = Signal()

    def __init__(self, lib: Library):
        super().__init__()
        self.setObjectName("page")
        self.lib = lib

        self.scheduled = None
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._tick)
        # Legacy controls remain in memory for compatibility with old schedules,
        # but are never top-level windows or visible after repetition moved to Settings.
        # Keep the English source key here.  Translation dictionaries are keyed
        # by the source language; using a Portuguese sentence made this label
        # stay Portuguese in every other language.
        self.repeat = QCheckBox(t("Repeat campaign after completing the list"), self)
        self.period = QSpinBox()
        self.period.setRange(1, 999999)
        self.units = QComboBox()
        self.units.addItem(t("Hours"), 3600)
        self.units.addItem(t("Days"), 86400)
        self.rounds = QSpinBox()
        self.rounds.setRange(0, 999999)
        self.rounds.setSpecialValueText(t("Until canceled"))
        self.rounds.setValue(1)
        self.extra_rounds = label(t("Extra rounds"))
        self.repeat_info = label(t("Keep MailDesk open. Use only for contacts who agreed to repeated messages."), "muted", wrap=True)
        self.next_round = label("", "badge", wrap=True)
        self.cancel_button = button(t("Cancel repetition"), "danger", self.cancel_repeat)
        self.repeat.toggled.connect(self._repeat_ui)
        self._repeat_ui()

        self.mix = QCheckBox(t("Randomize saved templates per recipient"))
        self.pool = QListWidget()
        self.pool.setFixedHeight(105)
        self.pool.hide()
        self.draws = {}
        self.redraw = button(t("Draw again"), on_click=self._redraw)
        self.redraw.hide()
        self.mix.toggled.connect(self._toggle_mix)
        self.pool.itemChanged.connect(self._redraw)
        self.template_box = QComboBox()
        self.template_box.setMinimumWidth(240)
        self.template_box.activated.connect(self._load_template)
        save_template = button(t("Save as template"), on_click=self._save_as_template)

        self.list_box = QComboBox()
        self.list_box.setMinimumWidth(240)
        self.list_box.currentIndexChanged.connect(self._recount)
        self.extra = QLineEdit()
        self.extra.setPlaceholderText(t("Or type addresses, separated by commas"))
        self.extra.textChanged.connect(self._recount)
        self.count = label("", "badge")
        self.problem = label("", "warnNote", wrap=True)
        self.problem.hide()

        self.save_template = save_template
        self.editor = MessageEditor()
        self.editor.changed.connect(self._check)

        self.preview_button = button(t("Preview"), on_click=self._preview)
        self.test_button = button(t("Send a test to me"), on_click=self._send_test)
        self.send_button = button("", "primary", self._send)

        content = QWidget()
        content.setObjectName("page")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(16)
        layout.addLayout(page_header(t("New message"),
                                     t("Each person gets their own copy, so nobody sees the other addresses.")))
        layout.addWidget(card(
            row(label(t("Start from a template"), "sectionTitle"), None, self.template_box, save_template),
            row(self.mix, None, self.redraw), self.pool,
        ))
        layout.addWidget(card(
            row(label(t("To"), "sectionTitle"), None, self.count),
            row(self.list_box, self.extra),
            self.problem,
        ))
        self.editor_card = card(label(t("Message"), "sectionTitle"), self.editor)
        layout.addWidget(self.editor_card, 1)
        self.mix_hint = label(t("Using saved templates only. Preview the assignments before sending."), "muted", wrap=True)
        self.mix_hint.hide()
        layout.addWidget(self.mix_hint)
        layout.addLayout(row(None, self.preview_button, self.test_button, self.send_button))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)
        self.refresh()

    # ----- data -----
    def refresh(self) -> None:
        current_list = self.list_box.currentData()
        self.list_box.blockSignals(True)
        self.list_box.clear()
        self.list_box.addItem(t("Choose a contact list…"), None)
        for lst in self.lib.contacts.all():
            self.list_box.addItem(t("{name}  ({n} people)").format(name=lst.name, n=len(lst.contacts)), lst.id)
        index = self.list_box.findData(current_list)
        self.list_box.setCurrentIndex(max(index, 0))
        self.list_box.blockSignals(False)

        checked = self._checked()
        self.pool.blockSignals(True)
        self.pool.clear()
        active_template = self.template_box.currentData()
        self.template_box.clear()
        self.template_box.addItem(t("Blank message"), None)
        for template in self.lib.templates.all():
            self.template_box.addItem(template.name, template.id)
            item = QListWidgetItem(template.name + " — " + template.subject)
            item.setData(Qt.ItemDataRole.UserRole, template.id)
            item.setCheckState(Qt.CheckState.Checked if template.id in checked else Qt.CheckState.Unchecked)
            self.pool.addItem(item)
        self.template_box.setCurrentIndex(max(0, self.template_box.findData(active_template)))
        self.pool.blockSignals(False)
        if checked != self._checked():
            self.draws.clear()
        self._recount()

    def _checked(self):
        return [self.pool.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.pool.count())
                if self.pool.item(i).checkState() == Qt.CheckState.Checked]

    def _toggle_mix(self, active):
        for widget in (self.pool, self.redraw, self.mix_hint):
            widget.setVisible(active)
        self.editor_card.setVisible(not active)
        self.template_box.setEnabled(not active)
        self.save_template.setEnabled(not active)
        self._redraw()

    def _redraw(self, *_):
        self.draws.clear()
        self._check()
        if self.mix.isChecked() and self.preview_button.isEnabled() and self.sender() is self.redraw:
            self._preview()

    def _models(self):
        return [self.lib.templates.get(key) for key in self._checked()] if self.mix.isChecked() else []

    def _plan(self, people):
        models = self._models()
        if not models:
            return {}
        # Keep the preview stable when sending a test or adding more recipients.
        addresses = [p.email for p in people]
        prefix = list(self.draws)
        shared = min(len(prefix), len(addresses))
        if prefix[:shared] != addresses[:shared]:
            self.draws.clear()
        keys = [m.id for m in models]
        previous = None
        for index, address in enumerate(addresses):
            if index % len(keys) == 0:
                remaining = keys.copy()
            if address not in self.draws:
                eligible = [k for k in remaining if k != previous] or remaining
                self.draws[address] = random.choice(eligible) if len(eligible) > 1 else eligible[0]
            previous = self.draws[address]
            remaining.remove(previous)
        return {email: self.lib.templates.get(self.draws[email]) for email in addresses}

    def recipients(self) -> list[Contact]:
        people: list[Contact] = []
        seen: set[str] = set()
        lst = self.lib.contacts.get(self.list_box.currentData()) if self.list_box.currentData() else None
        typed = contacts_from_text(self.extra.text())
        for person in (lst.contacts if lst else []) + typed.contacts:
            if person.email.casefold() not in seen:
                seen.add(person.email.casefold())
                people.append(person)
        return people

    def fields(self) -> list[str]:
        lst = self.lib.contacts.get(self.list_box.currentData()) if self.list_box.currentData() else None
        return lst.columns() if lst else ["name", "first_name", "email"]

    def load(self, subject: str, body_html: str, attachments: list[str], people: list[Contact] | None = None) -> None:
        self.mix.setChecked(False)
        self.template_box.setCurrentIndex(0)
        self.editor.set_content(subject, body_html, attachments)
        if people is not None:
            self.list_box.setCurrentIndex(0)
            self.extra.setText(", ".join(p.email for p in people))
        self._check()

    def use_template(self, template_id: str) -> None:
        self.mix.setChecked(False)
        self.refresh()
        index = self.template_box.findData(template_id)
        if index >= 0:
            self.template_box.setCurrentIndex(index)
            self._load_template(index)

    def _load_template(self, index: int) -> None:
        template = self.lib.templates.get(self.template_box.itemData(index)) if index > 0 else None
        if template is None:
            if index == 0 and (self.editor.subject.text() or self.editor.body_html()):
                if ask(self, t("Blank message"), t("Clear the message you are writing?"), t("Clear")):
                    self.editor.set_content("", "", [])
            return
        self.editor.set_content(template.subject, template.body_html, template.attachments)
        self._check()

    def _save_as_template(self) -> None:
        name, ok = QInputDialog.getText(self, t("Save as template"), t("Template name:"),
                                        text=self.template_box.currentText() if self.template_box.currentIndex() > 0 else "")
        if not ok:
            return
        existing = next((x for x in self.lib.templates.all() if x.name.casefold() == name.strip().casefold()), None)
        if existing and not ask(self, t("Save as template"),
                                t('Replace the template "{name}"?').format(name=existing.name), t("Replace")):
            return
        template = Template(name=name, subject=self.editor.subject.text(), body_html=self.editor.body_html(),
                            attachments=self.editor.attachments(), id=existing.id if existing else "")
        try:
            saved = self.lib.templates.save(template)
        except TemplateError as exc:
            warn(self, t("Save as template"), t(str(exc)))
            return
        self.refresh()
        self.template_box.setCurrentIndex(self.template_box.findData(saved.id))

    # ----- checks -----
    def _recount(self) -> None:
        people = self.recipients()
        self.count.setText(t("{n} people").format(n=len(people)))
        self.send_button.setText(t("Send to {n} people").format(n=len(people)) if people else t("Send"))
        self.editor.set_fields(self.fields())
        self._check()

    def _check(self) -> list[str]:
        """Problems that block sending, shown under the recipients."""
        problems = []
        typed = contacts_from_text(self.extra.text())
        if typed.invalid:
            problems.append(t("Not valid addresses: {list}").format(list=", ".join(v for _, v in typed.invalid[:5])))
        texts = [self.editor.subject.text(), self.editor.body_html()]
        if self.mix.isChecked():
            models = self._models()
            if len(models) < 2 or any(not m.subject.strip() or not m.body_html.strip() for m in models):
                problems.append(t("Select at least two complete templates. Each includes its own subject, message and attachments."))
            texts = [text for m in models for text in (m.subject, m.body_html)]
        missing = unknown_fields(texts, set(self.fields()))
        if missing:
            problems.append(t("These fields are not in the contact list: {list}. Remove them or give them a fallback, "
                              "like {{name|there}}.").format(list=", ".join("{" + m + "}" for m in missing)))
        self.problem.setText("\n".join(problems))
        self.problem.setVisible(bool(problems))
        ready = bool(self.recipients()) and not problems
        self.send_button.setEnabled(ready)
        self.preview_button.setEnabled(ready if self.mix.isChecked() else bool(self.recipients()))
        self.test_button.setEnabled(not problems if self.mix.isChecked() else True)
        return problems

    def _ready(self, people: list[Contact], test: bool = False) -> tuple | None:
        """Account, password and attachments, or None after telling the user what's missing."""
        account = self.lib.accounts.load()
        password = self.lib.accounts.password(account) if account.email else None
        if not account.email or not account.host or not password:
            if ask(self, t("Set up your account"), t("Add the e-mail account to send from first."), t("Open settings")):
                self.open_settings.emit()
            return None
        if not self.mix.isChecked() and not self.editor.subject.text().strip():
            warn(self, t("Subject"), t("Write a subject first."))
            return None
        if not self.mix.isChecked() and not self.editor.body_html():
            warn(self, t("Message"), t("Write the message first."))
            return None
        if self._check():
            return None
        if not test:
            left = self.lib.settings.daily_limit - self.lib.history.sent_today()
        try:
            if self.mix.isChecked():
                files = {m.id: load_attachments(m.attachments) for m in self._models()}
            else:
                files = load_attachments(self.editor.attachments())
        except ComposeError as exc:
            warn(self, t("Attachments"), t(str(exc)))
            return None
        return account, password, files

    # ----- actions -----
    def _preview(self) -> None:
        account = self.lib.accounts.load()
        from_line = f"{account.from_name} <{account.email}>" if account.email else t("(account not set up yet)")
        PreviewDialog(self, from_line=from_line, people=self.recipients(), subject=self.editor.subject.text(),
                      body_html=self.editor.body_html(), attachments=self.editor.attachments(), variants=self._plan(self.recipients())).exec()

    def _send_test(self) -> None:
        people = self.recipients()
        ready = self._ready(people[:1], test=True)
        if not ready:
            return
        account, password, files = ready
        sample = people[0] if people else Contact(account.email, account.from_name)
        me = Contact(account.email, sample.name, dict(sample.fields))
        model = self._plan([sample]).get(sample.email)
        subject, body = self.editor.subject.text(), self.editor.body_html()
        if model:
            subject, body, files = model.subject, model.body_html, files[model.id]
        job = Job(account, password, [me], t("[Test] ") + subject, body, files, pause=0)
        job.model_names[me.email] = model.name if model else (self.template_box.currentText() if self.template_box.currentData() else "")
        SendDialog(self, job, theme=self.lib.settings.theme, on_result=lambda r: None).exec()

    def _send(self) -> None:
        people = self.recipients()
        ready = self._ready(people)
        if not ready:
            return
        prefs = self.lib.settings
        config = dict(window_start=prefs.window_start, window_end=prefs.window_end,
                      weekdays=prefs.allowed_weekdays, start=prefs.campaign_start_date,
                      end=prefs.campaign_end_date)
        if not self.lib.campaigns.due(config):
            warn(self, t("Campaign schedule"), t("The campaign is outside its allowed date, weekday or time window."))
            return
        left = max(0, prefs.daily_limit - self.lib.history.sent_today())
        if left <= 0:
            warn(self, t("Daily limit"), t("The daily sending limit has already been reached."))
            return
        people = people[:left]
        account, password, files = ready
        question = t("Send a personal copy to {n} people from {email}?").format(n=len(people), email=account.email)
        repeat = prefs.repeat_enabled and not self.scheduled
        if repeat:
            question += "\n\n" + t("Repeat the same messages and attachments after each round: {n} {unit}. Extra rounds: {count}.").format(
                n=prefs.repeat_interval, unit=prefs.repeat_unit, count=(t("Until canceled") if prefs.repeat_rounds == 0 else prefs.repeat_rounds))
        if not ask(self, t("Send"), question, t("Send now")):
            return
        lst = self.lib.contacts.get(self.list_box.currentData()) if self.list_box.currentData() else None
        name = lst.name if lst else t("Typed addresses")
        plan = self._plan(people)
        if plan:
            group = {email: m.id for email, m in plan.items()}
            counts = Counter(group.values())
            batches = {m.id: dict(subject=m.subject, body_html=m.body_html, attachments=list(m.attachments),
                                list_name=name, template_name=m.name, total=counts[m.id])
                       for m in self._models() if counts[m.id]}
            job = Job(account, "", people, "", "", pause=self.lib.settings.pause_min_seconds,
                      pause_min=self.lib.settings.pause_min_seconds, pause_max=self.lib.settings.pause_max_seconds,
                      variants={email: (m.subject, m.body_html, files[m.id]) for email, m in plan.items()})
        else:
            group = {p.email: "" for p in people}
            job = Job(account, "", people, self.editor.subject.text(), self.editor.body_html(), files,
                      pause=self.lib.settings.pause_min_seconds,
                      pause_min=self.lib.settings.pause_min_seconds, pause_max=self.lib.settings.pause_max_seconds)
            batches = {"": dict(subject=job.subject, body_html=job.body_html, attachments=self.editor.attachments(),
                                list_name=name, template_name=self.template_box.currentText() if self.template_box.currentIndex() > 0 else "",
                                total=len(people))}
        job.model_names = {addr: batches[key]["template_name"] for addr, key in group.items()}
        schedule = Schedule(deepcopy(job), batches, group,
                            prefs.repeat_interval * (3600 if prefs.repeat_unit == "hours" else 86400),
                            prefs.repeat_rounds)
        ok = self._deliver(schedule, password, repeat)
        self.draws.clear()
        if repeat and ok:
            self.scheduled = schedule
            self._arm()
        elif repeat:
            self.cancel_repeat()

    def _deliver(self, schedule, password, automatic):
        ids = {key: self.lib.history.start(**values) for key, values in schedule.batches.items()}
        job = replace(schedule.job, password=password, pause=self.lib.settings.pause_min_seconds,
                      pause_min=self.lib.settings.pause_min_seconds, pause_max=self.lib.settings.pause_max_seconds)
        dialog = SendDialog(self, job, theme=self.lib.settings.theme,
                            on_result=lambda r: self.lib.history.record(ids[schedule.group[r.contact.email]], r))
        dialog.auto_close = automatic
        dialog.exec()
        dialog.wait()
        self.sent.emit()
        ok = dialog.counts["sent"] == len(job.recipients) and not dialog.worker.stopping
        job.password = ""
        dialog.deleteLater()
        return ok

    def _repeat_ui(self):
        # Repetition is configured only in Settings > Envio. Never expose the
        # former compose controls as independent widgets.
        for field in (self.repeat, self.period, self.units, self.rounds,
                      self.extra_rounds, self.repeat_info, self.next_round,
                      self.cancel_button):
            field.hide()

    def _arm(self):
        self.scheduled.due = time() + self.scheduled.interval
        self._show_due()
        self.timer.start()

    def _show_due(self):
        s = self.scheduled
        self.next_round.setText(t("Next round: {date} • {n} contacts • Remaining: {count}").format(
            date=datetime.fromtimestamp(s.due).strftime("%d/%m/%Y %H:%M:%S"), n=len(s.job.recipients),
            count=s.remaining or t("Until canceled")))
        self._repeat_ui()

    def transfer_schedule(self, other):
        self.timer.stop()
        other.scheduled, self.scheduled = self.scheduled, None
        other._show_due()
        other.timer.start()

    def cancel_repeat(self):
        self.timer.stop()
        self.scheduled = None
        self.repeat.setChecked(False)
        self._repeat_ui()

    def _tick(self):
        s = self.scheduled
        if not s or time() < s.due or QApplication.activeModalWidget() is not None:
            return
        self.timer.stop()
        try:
            current = self.lib.accounts.load()
            password = self.lib.accounts.password(current) if current == s.job.account else None
            if not password or self.lib.history.sent_today() + len(s.job.recipients) > self.lib.settings.daily_limit:
                self.cancel_repeat()
                warn(self, t("Repeat"), t("Repetition canceled. Check your account and daily limit."))
                return
            if not self._deliver(s, password, True) or s.remaining == 1:
                self.cancel_repeat()
                return
            if s.remaining:
                s.remaining -= 1
            self._arm()
        except Exception as exc:
            self.cancel_repeat()
            warn(self, t("Repeat"), t("Unexpected problem: ") + str(exc))

    def focus_editor(self) -> None:
        self.editor.subject.setFocus(Qt.FocusReason.OtherFocusReason)
