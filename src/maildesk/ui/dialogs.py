"""Preview each person's copy, and the live sending window."""

from __future__ import annotations

from collections.abc import Callable
import time
import math
import threading
from PySide6.QtCore import QTimer

from PySide6.QtCore import QObject, Qt, QThread, Signal, Slot
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QHeaderView,
    QPlainTextEdit,
    QProgressBar,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
)

from ..contacts import Contact
from ..render import blank_fields, fill, fill_subject
from ..sender import FAILED, SENT, Job, Result, SendError, connect, send_all
from .i18n import t
from .theme import status_colour
from .widgets import button, label, plain_tip, row

STATUS_TEXT = {SENT: "Sent", FAILED: "Failed", "skipped": "Not sent"}


class PreviewDialog(QDialog):
    """Shows exactly what each person will get."""

    def __init__(self, parent, *, from_line: str, people: list[Contact], subject: str, body_html: str,
                 attachments: list[str], variants=None):
        super().__init__(parent)
        self.setWindowTitle(t("Preview"))
        self.resize(760, 640)
        self.people = people
        self.variants = variants or {}
        self.subject = subject
        self.body_html = body_html

        self.choose = QComboBox()
        for person in self.people:
            self.choose.addItem(f"{person.name}  <{person.email}>" if person.name else person.email)
        self.choose.currentIndexChanged.connect(self._show)
        self.head = label("", wrap=True, rich=True)
        self.head.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.note = label("", "warnNote", wrap=True)
        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(False)
        files = ", ".join(a.replace("\\", "/").rsplit("/", 1)[-1] for a in attachments) or t("None")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)
        layout.addLayout(row(label(t("Show the copy for:"), "sectionTitle"), self.choose, None))
        layout.addWidget(label(t("From: ") + from_line, "muted"))
        layout.addWidget(self.head)
        layout.addWidget(self.note)
        layout.addWidget(self.view, 1)
        self.files = label(t("Attachments: ") + files, "muted", wrap=True)
        layout.addWidget(self.files)
        layout.addLayout(row(None, button(t("Close"), "primary", self.accept)))
        self._show(0)

    def _show(self, index: int) -> None:
        if not self.people:
            return
        person = self.people[index]
        if self.variants:
            model = self.variants[person.email]
            self.subject, self.body_html = model.subject, model.body_html
            self.files.setText(model.name + " • " + t("Attachments: ") + (", ".join(model.attachments) or t("None")))
        values = person.values()
        to = f"{person.name} <{person.email}>" if person.name else person.email
        self.head.setText(f"<b>{t('To: ')}</b>{_esc(to)}<br><b>{t('Subject: ')}</b>{_esc(fill_subject(self.subject, values))}")
        missing = blank_fields([self.subject, self.body_html], values)
        self.note.setVisible(bool(missing))
        self.note.setText(t("This person has no value for: {fields}. It will be left blank.").format(
            fields=", ".join("{" + m + "}" for m in missing)))
        self.view.setHtml(fill(self.body_html, values, as_html=True))


def _error(text: str) -> str:
    """Translate the sender's fixed messages; server replies stay as the server wrote them."""
    if text.startswith("The server refused this address:"):
        return t("The server refused this address.") + text.removeprefix("The server refused this address.")
    return t(text)


def _esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class _Worker(QObject):
    result = Signal(int, object)
    failed = Signal(str)
    finished = Signal()
    connection_lost = Signal(str)
    connection_restored = Signal()

    def __init__(self, job: Job):
        super().__init__()
        self.job = job
        self.stopping = False
        self._resume = threading.Event()
        self._resume.clear()

    def continue_after_connection(self) -> None:
        self._resume.set()

    def wait_for_connection(self) -> bool:
        self.connection_lost.emit("A conexão SMTP foi perdida durante o envio.")
        # The worker owns the socket and performs the automatic retry, so the UI stays responsive.
        time.sleep(10)
        if self.stopping:
            return False
        try:
            test = connect(self.job.account, self.job.password)
            test.quit()
            self.connection_restored.emit()
            return True
        except Exception:
            self.connection_lost.emit("A reconexão automática falhou. Clique em Continuar envio para tentar novamente.")
        while not self.stopping:
            self._resume.wait(0.25)
            if self._resume.is_set():
                self._resume.clear()
                try:
                    test = connect(self.job.account, self.job.password)
                    test.quit()
                    self.connection_restored.emit()
                    return True
                except Exception as exc:
                    self.connection_lost.emit(f"Não foi possível reconectar: {exc}")
        return False

    @Slot()
    def run(self) -> None:
        try:
            send_all(self.job, on_result=lambda i, r: self.result.emit(i, r), should_stop=lambda: self.stopping,
                     wait_for_connection=self.wait_for_connection)
        except SendError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:  # shown to the user rather than crashing the app
            self.failed.emit(t("Unexpected problem: ") + str(exc))
        finally:
            self.finished.emit()


class SendDialog(QDialog):
    """Sends in the background and shows each person's result as it happens."""

    def __init__(self, parent, job: Job, *, theme: str, on_result: Callable[[Result], None]):
        super().__init__(parent)
        # Keep the send worker running while the progress window is minimized.
        # QDialog does not show a minimize button unless it is requested.
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowSystemMenuHint
        )
        self.setWindowTitle(t("Sending"))
        self.resize(830, 560)
        self.theme = theme
        self.on_result = on_result
        self.total = len(job.recipients)
        self.counts = {SENT: 0, FAILED: 0, "skipped": 0}
        self.auto_close = False
        self.running = True

        self.title = label(t("Sending {n} personal copies…").format(n=self.total), "sectionTitle")
        self.progress = QProgressBar()
        self.progress.setRange(0, self.total)
        self.progress.setValue(0)
        self.counter = label("", "muted")
        self.message_names = []
        for person in job.recipients:
            subject = job.variants[person.email][0] if person.email in job.variants else job.subject
            self.message_names.append(job.model_names.get(person.email) or fill_subject(subject, person.values()))
        self.countdown = label("", "muted", wrap=True)
        self.countdown.hide()
        self.clock = QTimer(self)
        self.clock.setInterval(500)
        self.clock.timeout.connect(self._remaining)
        self.error = label("", "badNote", wrap=True)
        self.error.hide()
        self.connection_note = label("", "badNote", wrap=True)
        self.connection_note.hide()
        self.continue_button = button(t("Continuar envio"), "primary", self._continue_send)
        self.continue_button.hide()
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([t("E-mail"), t("Status"), t("Message"), t("Problem")])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        header.resizeSection(0, 235)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.stop_button = button(t("Stop"), "danger", self._stop)
        self.close_button = button(t("Close"), "primary", self.accept)
        self.close_button.setEnabled(False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)
        layout.addWidget(self.title)
        layout.addWidget(self.progress)
        layout.addWidget(self.counter)
        layout.addWidget(self.countdown)
        layout.addWidget(self.error)
        layout.addWidget(self.connection_note)
        layout.addWidget(self.continue_button)
        layout.addWidget(self.table, 1)
        layout.addLayout(row(None, self.stop_button, self.close_button))
        self._count()

        self.thread = QThread(self)
        self.worker = _Worker(job)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.result.connect(self._result)
        self.worker.failed.connect(self._failed)
        self.worker.connection_lost.connect(self._connection_lost)
        self.worker.connection_restored.connect(self._connection_restored)
        self.worker.finished.connect(self._finished)
        self.worker.finished.connect(self.thread.quit, Qt.ConnectionType.DirectConnection)  # quit is thread-safe
        self.thread.start()

    def _result(self, index: int, result: Result) -> None:
        self.countdown.hide()
        self.clock.stop()
        if index + 1 < self.total and self.worker.job.pause > 0 and result.status == SENT:
            self.next_message = self.message_names[index + 1]
            self.deadline = time.monotonic() + self.worker.job.pause
            self._remaining()
            self.clock.start()
        self.on_result(result)
        self.counts[result.status] = self.counts.get(result.status, 0) + 1
        r = self.table.rowCount()
        self.table.insertRow(r)
        status = QTableWidgetItem(t(STATUS_TEXT.get(result.status, result.status)))
        status.setForeground(QColor(status_colour(self.theme, result.status)))
        for col, item in enumerate((QTableWidgetItem(result.contact.email), status, QTableWidgetItem(self.message_names[index]), QTableWidgetItem(_error(result.error)))):
            item.setToolTip(plain_tip(item.text()))
            self.table.setItem(r, col, item)
        self.table.scrollToBottom()
        self.progress.setValue(index + 1)
        self._count()

    def _remaining(self):
        left = math.ceil(self.deadline - time.monotonic())
        if left <= 0:
            self.clock.stop()
            self.countdown.hide()
            return
        hours, rem = divmod(left, 3600)
        timer = t("Next e-mail in {delay}").format(delay=f"{hours:02d}:{rem // 60:02d}:{rem % 60:02d}")
        self.countdown.setText(f"{timer}  •  {self.next_message}")
        self.countdown.show()

    def _count(self) -> None:
        self.counter.setText(t("{sent} sent · {failed} failed · {skipped} not sent · {left} left").format(
            sent=self.counts[SENT], failed=self.counts[FAILED], skipped=self.counts["skipped"],
            left=self.total - sum(self.counts.values())))

    def _failed(self, message: str) -> None:
        self.error.setText(message)
        self.error.show()

    def _connection_lost(self, message: str) -> None:
        self.connection_note.setText(message)
        self.connection_note.show()
        # The first notification starts the automatic 10-second retry. Any
        # subsequent notification means that retry failed and needs user input.
        if "perdida durante" not in message:
            self.continue_button.show()
            self.continue_button.setEnabled(True)
        self.setWindowTitle(t("Perda de conexão"))

    def _connection_restored(self) -> None:
        self.connection_note.hide()
        self.continue_button.hide()
        self.setWindowTitle(t("Sending"))

    def _continue_send(self) -> None:
        self.continue_button.setEnabled(False)
        self.worker.continue_after_connection()

    def _stop(self) -> None:
        self.worker.stopping = True
        self.stop_button.setEnabled(False)
        self.stop_button.setText(t("Stopping…"))

    def _finished(self) -> None:
        self.clock.stop()
        self.countdown.hide()
        self.running = False
        if self.auto_close and self.counts[SENT] == self.total and not self.worker.stopping:
            self.thread.wait()
            self.accept()
            return
        self.stop_button.hide()
        self.close_button.setEnabled(True)
        if self.error.isVisible() and not sum(self.counts.values()):
            self.title.setText(t("Nothing was sent"))
        else:
            self.title.setText(t("Done: {sent} of {total} sent").format(sent=self.counts[SENT], total=self.total))

    def wait(self) -> None:
        self.thread.wait()

    def reject(self) -> None:  # Esc or the window's X
        if self.running:
            self._stop()
            return
        super().reject()

    def closeEvent(self, event) -> None:
        if self.running:
            self._stop()
            event.ignore()
            return
        super().closeEvent(event)


class PasteDialog(QDialog):
    """Type or paste addresses: one per line, or separated by commas."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(t("Add people"))
        self.resize(520, 380)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Ali Hassan <ali@example.com>\nsara@example.com, omar@example.com")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        hint = t('Paste addresses: one per line, or separated by commas. "Name <address>" works too.')
        layout.addWidget(label(hint, wrap=True))
        layout.addWidget(self.text, 1)
        layout.addLayout(row(None, button(t("Cancel"), on_click=self.reject), button(t("Add"), "primary", self.accept)))
