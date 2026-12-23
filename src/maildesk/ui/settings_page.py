"""Settings: the account to send from, sending pace, theme and language."""

from __future__ import annotations

import os
from uuid import UUID
from PySide6.QtCore import Signal, QUrl, Qt, QTimer
from .providers import MS, PERSONAL, LINKS, guide
from .icons import icon
from .widgets import info, ask
from .. import microsoft
from PySide6.QtGui import QDesktopServices, QPalette, QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QLineEdit,
    QScrollArea,
    QSpinBox,
    QStyleFactory,
    QVBoxLayout,
    QWidget,
    QTimeEdit,
    QDateEdit,
    QCheckBox,
)
from PySide6.QtCore import QDate, QTime

from ..account import PRESETS, Account, AccountError, preset_for
from ..library import Library
from ..sender import SendError, connect
from .i18n import t
from .widgets import button, card, label, page_header, row, run_later, warn
from .theme import PALETTES, _arrow_urls

CUSTOM = "Other (your company's server)"


class SettingsPage(QWidget):
    look_changed = Signal()
    account_changed = Signal()

    def __init__(self, lib: Library):
        super().__init__()
        self.setObjectName("page")
        self.lib = lib
        self._task = None

        self.provider = QComboBox()
        for name in PRESETS:
            self.provider.addItem("Outlook.com / Hotmail" if name == PERSONAL else name, name)
        self.provider.addItem(t(CUSTOM), CUSTOM)
        self.provider.currentIndexChanged.connect(self._apply_preset)
        self.email = QLineEdit()
        self.email.setPlaceholderText("you@company.com")
        self.email.textEdited.connect(self._guess_provider)
        self.from_name = QLineEdit()
        self.from_name.setPlaceholderText(t("Your name or your company's name"))
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.eye = self.password.addAction(icon("eye"), QLineEdit.ActionPosition.TrailingPosition)
        self.eye.triggered.connect(self._toggle_password)
        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self._mask)
        self._mask()
        self.host = QLineEdit()
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.security = QComboBox()
        self.security.addItem("SSL", "ssl")
        self.security.addItem("STARTTLS", "starttls")
        self.username = QLineEdit()
        self.username.setPlaceholderText(t("Only if it is not your e-mail address"))
        self.status = label("", "okNote", wrap=True)
        self.status.hide()
        self.test_button = button(t("Test connection"), on_click=self._test)
        help_text = label("", "muted", wrap=True)
        self.help_text = help_text
        self.account_form = account_form = QFormLayout()
        account_form.setSpacing(10)
        account_form.addRow(t("Provider"), self.provider)
        account_form.addRow(t("E-mail address"), self.email)
        account_form.addRow(t("Name people see"), self.from_name)
        account_form.addRow(t("App password"), self.password)
        self.client_id = QLineEdit()
        self.client_id.setPlaceholderText(t("Public application ID, not a password"))
        account_form.addRow(t("Microsoft client ID"), self.client_id)
        self.provider_action = button("", on_click=self._provider_action)
        self.help_button = button("", on_click=self._help)
        self.help_button.setIcon(icon("info", "#5488df"))
        self.help_button.setAccessibleName(t("Instructions"))
        self.help_button.setFixedWidth(46)
        self.entra = button(t("Open Microsoft Entra"), on_click=lambda: QDesktopServices.openUrl(
            QUrl("https://entra.microsoft.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade")))
        account_form.addRow("", row(self.provider_action, self.help_button, self.entra, None))
        account_form.addRow(t("Server (SMTP)"), self.host)
        account_form.addRow(t("Port"), self.port)
        account_form.addRow(t("Security"), self.security)
        account_form.addRow(t("Login name"), self.username)

        self.disconnect_button = button(t("Disconnect"), "danger", self._disconnect)
        self.save_account = button(t("Save account"), "primary", self._save_account)
        self.pause = QSpinBox()
        self.pause.setRange(0, 999_999_999)
        self.pause.setSingleStep(1)
        self.pause.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.pause_unit = QComboBox()
        self.pause_unit.addItem(t("Seconds"), "seconds")
        self.pause_unit.addItem(t("Minutes"), "minutes")
        self.pause_min = QSpinBox(); self.pause_min.setRange(0, 999_999_999); self.pause_min.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.pause_max = QSpinBox(); self.pause_max.setRange(0, 999_999_999); self.pause_max.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.limit = QSpinBox()
        self.limit.setRange(1, 10000)
        self.limit.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.limit.setSuffix(t(" e-mails"))
        self.window_start = QTimeEdit(); self.window_start.setDisplayFormat("HH:mm")
        self.window_end = QTimeEdit(); self.window_end.setDisplayFormat("HH:mm")
        self.weekdays = [QCheckBox(t(x)) for x in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")]
        self.campaign_start = QDateEdit(); self.campaign_start.setCalendarPopup(True); self.campaign_start.setDisplayFormat("dd/MM/yyyy")
        self.campaign_end = QDateEdit(); self.campaign_end.setCalendarPopup(True); self.campaign_end.setDisplayFormat("dd/MM/yyyy")
        self.repeat_enabled = QCheckBox(t("Repeat campaign after completing the list"))
        self.repeat_rounds = QSpinBox(); self.repeat_rounds.setRange(0, 999999); self.repeat_rounds.setSpecialValueText(t("Until canceled"))
        for widget in (self.window_start, self.window_end, self.campaign_start, self.campaign_end):
            widget.setObjectName("sendingCalendarInput")
        sending_form = QFormLayout()
        sending_form.setSpacing(10)
        sending_form.addRow(t("Random wait minimum"), row(self.pause_min, self.pause_unit))
        sending_form.addRow(t("Random wait maximum"), row(self.pause_max, self.pause_unit))
        sending_form.addRow(t("Most e-mails per day"), self.limit)
        sending_form.addRow(t("Sending window"), row(self.window_start, label(t("until")), self.window_end))
        sending_form.addRow(t("Allowed days"), row(*self.weekdays))
        sending_form.addRow(t("Campaign period"), row(self.campaign_start, label(t("until")), self.campaign_end))
        sending_form.addRow("", self.repeat_enabled)
        sending_form.addRow(t("Number of repetitions"), self.repeat_rounds)

        self.theme = QComboBox()
        self.theme.addItem(t("Light"), "light")
        self.theme.addItem(t("Dark"), "dark")
        self.language = QComboBox()
        self.language.addItem("Português (Brasil)", "pt_BR")
        self.language.addItem("English", "en")
        self.language.addItem("العربية", "ar")
        for name, code in (("Español", "es"), ("Français", "fr"), ("Italiano", "it"),
                           ("Deutsch", "de"), ("Nederlands", "nl"), ("Русский", "ru"),
                           ("日本語", "ja"), ("中文", "zh"), ("Türkçe", "tr")):
            self.language.addItem(name, code)
        look_form = QFormLayout()
        look_form.setSpacing(10)
        look_form.addRow(t("Theme"), self.theme)
        look_form.addRow(t("Language"), self.language)

        content = QWidget()
        content.setObjectName("page")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(16)
        layout.addLayout(page_header(t("Settings"), t("MailDesk sends from your own account, so replies come back to you.")))
        layout.addWidget(card(label(t("Account"), "sectionTitle"), help_text, account_form, self.status,
                              row(self.disconnect_button, None, self.test_button, self.save_account)))
        layout.addWidget(card(label(t("Sending"), "sectionTitle"),
                              label(t("Use your provider's sending limits."), "muted", wrap=True),
                              sending_form, row(None, button(t("Save"), "primary", self._save_prefs))))
        layout.addWidget(card(label(t("Look"), "sectionTitle"), look_form,
                              row(None, button(t("Save"), "primary", self._save_prefs))))
        layout.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)
        self.load()

    def load(self) -> None:
        account = self.lib.accounts.load()
        self._mask()
        self.password.clear()
        from ..store import read_json
        default_id = read_json(self.lib.root / "microsoft-app.json", {}).get("client_id", "")
        self.client_id.setText(account.client_id or os.getenv("MAILDESK_MICROSOFT_CLIENT_ID") or default_id)
        self.disconnect_button.setVisible(bool(account.email))
        self.provider.blockSignals(True)
        by_host = next((name for name, (host, _, _) in PRESETS.items() if host == account.host), None)
        if account.host:
            index = self.provider.findData(by_host or CUSTOM)
        else:
            index = self.provider.findData(preset_for(account.email) or "Gmail")
        self.provider.setCurrentIndex(max(index, 0))
        self.provider.blockSignals(False)
        self.email.setText(account.email)
        self.from_name.setText(account.from_name)
        self.username.setText(account.username)
        self._apply_preset(reset=False)
        if account.host and by_host is None:
            self.host.setText(account.host)
            self.port.setValue(int(account.port))
            self.security.setCurrentIndex(max(self.security.findData(account.security), 0))
        saved = bool(account.email and self.lib.accounts.password(account))
        self.password.setPlaceholderText(t("Saved. Type a new one to change it.") if saved else t("Paste the app password"))
        s = self.lib.settings
        self.pause_unit.setCurrentIndex(self.pause_unit.findData(s.pause_unit))
        self.pause.setValue(int(s.pause_seconds // (60 if s.pause_unit == "minutes" else 1)))
        factor = 60 if s.pause_unit == "minutes" else 1
        self.pause_min.setValue(int(s.pause_min_seconds // factor))
        self.pause_max.setValue(int(s.pause_max_seconds // factor))
        self.limit.setValue(s.daily_limit)
        self.window_start.setTime(QTime.fromString(s.window_start, "HH:mm"))
        self.window_end.setTime(QTime.fromString(s.window_end, "HH:mm"))
        for i, box in enumerate(self.weekdays): box.setChecked(i in s.allowed_weekdays)
        self.campaign_start.setDate(QDate.fromString(s.campaign_start_date, "yyyy-MM-dd") if s.campaign_start_date else QDate.currentDate())
        self.campaign_end.setDate(QDate.fromString(s.campaign_end_date, "yyyy-MM-dd") if s.campaign_end_date else QDate.currentDate().addYears(10))
        self.repeat_enabled.setChecked(s.repeat_enabled); self.repeat_rounds.setValue(s.repeat_rounds)
        self.theme.setCurrentIndex(max(self.theme.findData(s.theme), 0))
        self.language.setCurrentIndex(max(self.language.findData(s.language), 0))
        self._match_calendar_colors()

    def _match_calendar_colors(self):
        """Qt's native date/time editors otherwise keep a white Windows palette."""
        palette = self.palette()
        colors = PALETTES.get(self.lib.settings.theme, PALETTES["dark"])
        base, text, border = colors["input"], colors["text"], colors["border"]
        popup = QPalette()
        popup.setColor(QPalette.ColorRole.Window, QColor(colors["surface"]))
        popup.setColor(QPalette.ColorRole.Base, QColor(colors["surface"]))
        popup.setColor(QPalette.ColorRole.AlternateBase, QColor(colors["row_alt"]))
        popup.setColor(QPalette.ColorRole.Text, QColor(colors["text"]))
        popup.setColor(QPalette.ColorRole.WindowText, QColor(colors["text"]))
        popup.setColor(QPalette.ColorRole.Button, QColor(colors["input"]))
        popup.setColor(QPalette.ColorRole.ButtonText, QColor(colors["text"]))
        popup.setColor(QPalette.ColorRole.Highlight, QColor(colors["primary"]))
        popup.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
        fusion = QStyleFactory.create("Fusion")
        for widget in (self.window_start, self.window_end, self.campaign_start, self.campaign_end):
            if fusion is not None:
                widget.setStyle(fusion)
            widget.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
            line_edit = widget.lineEdit()
            if line_edit is not None:
                line_edit.setMouseTracking(True)
            widget_palette = widget.palette()
            widget_palette.setColor(QPalette.ColorRole.Base, QColor(base))
            widget_palette.setColor(QPalette.ColorRole.Text, QColor(text))
            widget_palette.setColor(QPalette.ColorRole.Button, QColor(base))
            widget_palette.setColor(QPalette.ColorRole.ButtonText, QColor(text))
            widget.setPalette(widget_palette)
            if isinstance(widget, QDateEdit):
                calendar = widget.calendarWidget()
                calendar.setPalette(popup)
                calendar.setStyleSheet(
                    f"QCalendarWidget {{ background: {colors['surface']}; color: {colors['text']}; }}"
                    f"QCalendarWidget QWidget {{ background: {colors['surface']}; color: {colors['text']}; }}"
                    f"QCalendarWidget QToolButton {{ background: {colors['input']}; color: {colors['text']}; "
                    f"border: none; padding: 4px; }}"
                    f"QCalendarWidget QSpinBox {{ background: {colors['input']}; color: {colors['text']}; "
                    f"border: 1px solid {colors['border']}; }}"
                    f"QCalendarWidget QAbstractItemView {{ background: {colors['surface']}; color: {colors['text']}; "
                    f"selection-background-color: {colors['primary']}; selection-color: #FFFFFF; }}"
                )
            up_svg, down_svg = _arrow_urls(text)
            soft, primary = colors["soft"], colors["primary"]
            widget.setStyleSheet(
                f"QTimeEdit, QDateEdit {{ background-color: {base}; color: {text}; "
                f"border: 1px solid {border}; border-radius: 7px; padding: 7px 28px 7px 10px; }}"
                f"QTimeEdit::up-button, QTimeEdit::down-button, QDateEdit::drop-down {{ "
                f"background: {base}; border: 1px solid {border}; width: 22px; }}"
                f"QTimeEdit::up-button:hover, QTimeEdit::down-button:hover, QDateEdit::drop-down:hover {{ "
                f"background: {soft}; border-color: {primary}; }}"
                f"QTimeEdit::up-button {{ subcontrol-origin: border; subcontrol-position: top right; "
                f"border-top-right-radius: 7px; }}"
                f"QTimeEdit::down-button {{ subcontrol-origin: border; subcontrol-position: bottom right; "
                f"border-bottom-right-radius: 7px; }}"
                f"QDateEdit::drop-down {{ subcontrol-origin: border; subcontrol-position: top right; "
                f"border-top-right-radius: 7px; border-bottom-right-radius: 7px; }}"
                f"QTimeEdit::up-arrow {{ width: 9px; height: 9px; image: url(\"{up_svg}\"); }}"
                f"QTimeEdit::down-arrow {{ width: 9px; height: 9px; image: url(\"{down_svg}\"); }}"
                f"QDateEdit::down-arrow {{ width: 9px; height: 9px; image: url(\"{down_svg}\"); }}"
            )
        spin_palette = self.repeat_rounds.palette()
        spin_palette.setColor(QPalette.ColorRole.Base, QColor(base))
        spin_palette.setColor(QPalette.ColorRole.Text, QColor(text))
        spin_palette.setColor(QPalette.ColorRole.Button, QColor(base))
        spin_palette.setColor(QPalette.ColorRole.ButtonText, QColor(text))
        self.repeat_rounds.setPalette(spin_palette)
    def _mask(self):
        self.hide_timer.stop()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.eye.setIcon(icon("eye", "#5488df"))
        self.eye.setToolTip(t("Show password"))

    def hideEvent(self, event):
        self._mask()
        super().hideEvent(event)

    def _toggle_password(self):
        if self.password.echoMode() == QLineEdit.EchoMode.Normal:
            self._mask()
        elif self.password.text():
            self.password.setEchoMode(QLineEdit.EchoMode.Normal)
            self.eye.setIcon(icon("eye_off", "#5488df"))
            self.eye.setToolTip(t("Hide password"))
            self.hide_timer.start(15000)

    def _help(self):
        info(self, self.provider.currentText(), guide(self.provider.currentData()))

    def _provider_action(self):
        provider = self.provider.currentData()
        if provider in MS:
            self._test(interactive=True)
        elif provider in LINKS:
            if not QDesktopServices.openUrl(QUrl(LINKS[provider])):
                self._show(LINKS[provider], False)
        else:
            self.host.setFocus()
            self._help()

    def _disconnect(self):
        account = self.lib.accounts.load()
        if not account.email or not ask(self, t("Disconnect"), account.email, t("Disconnect")):
            return
        if account.client_id:
            try:
                microsoft.disconnect(account)
            except Exception:
                self._show(t("Could not clear the local Microsoft session."), False)
                return
        else:
            self.lib.accounts.forget_password(account.login)
        from ..store import write_json
        write_json(self.lib.accounts.path, {})
        self.load()
        self.account_changed.emit()
        self.status.hide()

    def _apply_preset(self, *_, reset=True):
        self._mask()
        self.status.hide()
        provider = self.provider.currentData()
        is_ms = provider in MS
        if reset:
            self.password.clear()
            self.username.clear()
            self.password.setPlaceholderText(t("Paste the app password"))
        for field in (self.password, self.username, self.host, self.port, self.security):
            self.account_form.setRowVisible(field, not is_ms)
        self.account_form.setRowVisible(self.client_id, is_ms)
        self.save_account.setVisible(not is_ms)
        self.entra.setVisible(is_ms)
        if provider == CUSTOM:
            self.password.setPlaceholderText(t("Password for this SMTP server"))
        self.provider_action.setText({
            "Gmail": t("Create Google app password"), "Yahoo": t("Create Yahoo app password"),
            "Zoho": t("Create Zoho app password"), "Zoho Pro": t("Create Zoho app password"),
            CUSTOM: t("Manual setup")
        }.get(provider, t("Sign in with Microsoft")))
        self.help_button.setToolTip(guide(provider))
        self.help_text.setTextFormat(Qt.TextFormat.PlainText)
        self.help_text.setText(guide(provider).split(". ")[0].rstrip(".") + ".")
        if provider == CUSTOM and reset:
            self.host.clear()
            self.port.setValue(587)
            self.security.setCurrentIndex(self.security.findData("starttls"))
        preset = PRESETS.get(self.provider.currentData())
        custom = preset is None
        for widget in (self.host, self.port, self.security):
            widget.setEnabled(custom)
        if preset:
            host, port, security = preset
            self.host.setText(host)
            self.port.setValue(port)
            self.security.setCurrentIndex(self.security.findData(security))

    def _guess_provider(self) -> None:
        self._mask()
        self.status.hide()
        self.password.clear()
        self.password.setPlaceholderText(t("Paste the app password"))
        preset = preset_for(self.email.text().strip())
        if preset:
            self.provider.setCurrentIndex(self.provider.findData(preset))

    def _account(self) -> Account:
        account = Account(email=self.email.text().strip(), from_name=self.from_name.text(), host=self.host.text(),
                          port=self.port.value(), security=self.security.currentData(), username=self.username.text().strip())
        account.check()
        if self.provider.currentData() in MS:
            try:
                account.client_id = str(UUID(self.client_id.text().strip()))
            except ValueError:
                raise AccountError("Enter the Microsoft application ID. Click the information icon for setup.")
        return account

    def _typed_password(self):
        text = self.password.text()
        return "".join(text.split()) if self.provider.currentData() == "Gmail" else text

    def _show(self, text: str, good: bool) -> None:
        self.status.setObjectName("okNote" if good else "badNote")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.setText(text)
        self.status.show()

    def _save_account(self) -> None:
        try:
            account = self._account()
            if account.client_id:
                return
            password = self._typed_password()
            if not password and not self.lib.accounts.password(account):
                self._show(t("Paste the app password first."), False)
                return
            self.lib.accounts.save(account, password or None)
        except AccountError as exc:
            warn(self, t("Account"), t(str(exc)))
            return
        self.password.clear()
        self.load()
        self._show(t("Account saved."), True)
        self.account_changed.emit()

    def _test(self, checked=False, *, interactive=False) -> None:
        self._mask()
        try:
            account = self._account()
        except AccountError as exc:
            self._show(t(str(exc)), False)
            return
        password = self._typed_password() or self.lib.accounts.password(account)
        if not password:
            self._show(t("Paste the app password first."), False)
            return
        self._busy(True)
        self.test_button.setText(t("Testing…"))

        def attempt():
            if interactive:
                microsoft.sign_in(account)
            connect(account, password, timeout=20).quit()

        def done(_):
            if interactive:
                try:
                    self.lib.accounts.save(account)
                    from ..store import write_json
                    write_json(self.lib.root / "microsoft-app.json", {"client_id": account.client_id})
                    self.load()
                    self.account_changed.emit()
                except Exception:
                    self._reset_test()
                    self._show(t("Could not save account."), False)
                    return
            self._show(t("Connected. MailDesk can send from {email}.").format(email=account.email), True)
            self._reset_test()

        def failed(exc):
            message = t(str(exc)) if isinstance(exc, (SendError, microsoft.SignInError)) else t("Connection failed. Check the provider settings.")
            if isinstance(exc, SendError) and str(exc).startswith("Could not connect"):
                message = t("Connection failed. Check the provider settings.")
            self._show(message, False)
            self._reset_test()

        self._task = run_later(attempt, done, failed)

    def _busy(self, busy):
        for widget in (self.provider, self.email, self.password, self.from_name, self.username,
                       self.client_id, self.test_button, self.provider_action, self.disconnect_button, self.save_account):
            widget.setEnabled(not busy)
        for widget in (self.host, self.security, self.port):
            widget.setEnabled(not busy and self.provider.currentData() == CUSTOM)

    def _reset_test(self) -> None:
        self._busy(False)
        self.test_button.setText(t("Test connection"))

    def _save_prefs(self) -> None:
        s = self.lib.settings
        s.pause_unit = self.pause_unit.currentData()
        s.pause_seconds = self.pause.value() * (60 if s.pause_unit == "minutes" else 1)
        factor = 60 if s.pause_unit == "minutes" else 1
        s.pause_min_seconds = self.pause_min.value() * factor
        s.pause_max_seconds = self.pause_max.value() * factor
        s.pause_seconds = s.pause_min_seconds
        s.daily_limit = self.limit.value()
        s.window_start = self.window_start.time().toString("HH:mm")
        s.window_end = self.window_end.time().toString("HH:mm")
        s.allowed_weekdays = [i for i, box in enumerate(self.weekdays) if box.isChecked()]
        s.campaign_start_date = self.campaign_start.date().toString("yyyy-MM-dd")
        s.campaign_end_date = self.campaign_end.date().toString("yyyy-MM-dd")
        s.repeat_enabled = self.repeat_enabled.isChecked(); s.repeat_rounds = self.repeat_rounds.value()
        theme_or_language = (s.theme, s.language) != (self.theme.currentData(), self.language.currentData())
        s.theme = self.theme.currentData()
        s.language = self.language.currentData()
        self.lib.save_settings()
        self._show(t("Saved."), True)
        if theme_or_language:
            self.look_changed.emit()
