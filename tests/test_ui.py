"""The window opens in both languages, and a send through the interface reaches the fake server."""

import pytest
from fake_server import PASSWORD, USER, start
from PySide6.QtWidgets import QApplication, QMessageBox
from scripts_path import ui_strings  # noqa: F401  (adds scripts/ to the path)

from maildesk.account import Account
from maildesk.contacts import Contact, ContactList
from maildesk.library import Library
from maildesk.templates import Template
from maildesk.ui import dialogs
from maildesk.ui.i18n import set_language
from maildesk.ui.main_window import COMPOSE, HISTORY, SETTINGS, MainWindow
from maildesk.ui.theme import style_sheet


@pytest.fixture
def lib(tmp_path):
    library = Library(tmp_path / "lib")
    yield library
    library.close()


@pytest.fixture(autouse=True)
def english():
    set_language("en")
    yield
    set_language("en")


def window(qtbot, lib, theme="light"):
    QApplication.instance().setStyleSheet(style_sheet(theme))
    w = MainWindow(lib)
    qtbot.addWidget(w)
    return w


def test_every_interface_string_has_arabic():
    from maildesk.ui.arabic import ARABIC

    assert [s for s in ui_strings.ui_strings() if s not in ARABIC] == []


def test_opens_on_settings_until_an_account_exists(qtbot, lib):
    assert window(qtbot, lib).stack.currentIndex() == SETTINGS
    lib.accounts.save(Account(email=USER, host="smtp.gmail.com", port=465), password="x")
    assert window(qtbot, lib).stack.currentIndex() == COMPOSE


def test_arabic_dark_window_builds_every_page(qtbot, lib):
    set_language("ar")
    w = window(qtbot, lib, theme="dark")
    for index in range(5):
        w.show_page(index)
    assert w.compose.send_button.text() == "إرسال"


def test_compose_counts_people_and_blocks_unknown_fields(qtbot, lib):
    lib.contacts.save(ContactList("Customers", [Contact("a@example.com", "Ali", {"city": "Madaba"}),
                                                Contact("b@example.com", "Sara")]))
    w = window(qtbot, lib)
    page = w.compose
    page.refresh()
    page.list_box.setCurrentIndex(1)
    page.extra.setText("c@example.com, a@example.com")
    assert len(page.recipients()) == 3
    assert page.send_button.text() == "Send to 3 people"

    page.editor.subject.setText("Hi {name}")
    page.editor.body.setPlainText("Your code is {code}")
    assert page.problem.isVisibleTo(page) and "{code}" in page.problem.text()
    assert not page.send_button.isEnabled()

    page.editor.body.setPlainText("See you in {city|town}")
    assert not page.problem.isVisibleTo(page)
    assert page.send_button.isEnabled()


def test_template_loads_into_compose(qtbot, lib):
    saved = lib.templates.save(Template("Welcome", "Welcome {first_name}", "<p>Glad to have you</p>"))
    w = window(qtbot, lib)
    w.templates.refresh(saved.id)
    w.templates.use.emit(saved.id)
    assert w.stack.currentIndex() == COMPOSE
    assert w.compose.editor.subject.text() == "Welcome {first_name}"
    assert "Glad to have you" in w.compose.editor.body.toPlainText()


def test_send_through_the_interface(qtbot, lib, monkeypatch):
    controller, handler, port = start()
    try:
        lib.accounts.save(Account(email=USER, from_name="Blue Harbor", host="127.0.0.1", port=port, security="none"),
                          password=PASSWORD)
        lib.settings.pause_seconds = 0
        lib.contacts.save(ContactList("Team", [Contact("ali@example.com", "Ali"), Contact("nobody@example.com", "X"),
                                               Contact("sara@example.com", "Sara")]))
        monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
        monkeypatch.setattr("maildesk.ui.compose_page.ask", lambda *a: True)
        shown = []

        def run(self):
            shown.append(self)
            self.wait()
            QApplication.processEvents()
            return 1

        monkeypatch.setattr(dialogs.SendDialog, "exec", run)

        w = window(qtbot, lib)
        page = w.compose
        page.refresh()
        page.list_box.setCurrentIndex(1)
        page.editor.subject.setText("Hello {first_name}")
        page.editor.body.setPlainText("Meeting at 10.")
        page.send_button.click()

        assert [to for to, _ in handler.messages] == [["ali@example.com"], ["sara@example.com"]]
        qtbot.waitUntil(lambda: shown[0].progress.value() == 3)
        assert shown[0].counts == {"sent": 2, "failed": 1, "skipped": 0}

        w.show_page(HISTORY)
        summary = lib.history.sends()[0]
        assert (summary.sent, summary.failed, summary.list_name) == (2, 1, "Team")
        assert w.history.retry_button.text() == "Send again to 1 who didn't get it"
        w.history.retry_button.click()
        assert w.stack.currentIndex() == COMPOSE
        assert [p.email for p in page.recipients()] == ["nobody@example.com"]
    finally:
        controller.stop()


def test_names_from_files_are_never_shown_as_html(qtbot, lib):
    from PySide6.QtCore import Qt

    lib.contacts.save(ContactList('<img src="http://example.com/x.png">Team', [Contact("a@example.com")]))
    w = window(qtbot, lib)
    w.contacts.refresh()
    assert w.contacts.title.textFormat() == Qt.TextFormat.PlainText
    assert w.contacts.title.text().startswith("<img")

def test_pt_and_password_button(qtbot, lib, monkeypatch):
    from maildesk.ui.portuguese import PORTUGUESE
    from PySide6.QtWidgets import QPushButton
    from PySide6.QtGui import QDesktopServices
    assert not [s for s in ui_strings.ui_strings() if s not in PORTUGUESE]
    set_language("pt_BR")
    w = window(qtbot, lib)
    w.settings.language.setCurrentIndex(w.settings.language.findData("pt_BR"))
    w.settings._save_prefs()
    from maildesk.settings import load_settings
    assert load_settings(lib.root / "settings.json").language == "pt_BR"
    urls = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: urls.append(url.toString()))
    next(b for b in w.settings.findChildren(QPushButton) if b.text()=="Criar senha de app no Google").click()
    assert urls == ["https://myaccount.google.com/apppasswords"]


def test_random_preview_delivery(qtbot, lib, monkeypatch, tmp_path):
    from PySide6.QtCore import Qt
    controller, handler, port = start()
    try:
        lib.accounts.save(Account(email=USER, host="127.0.0.1", port=port, security="none"), password=PASSWORD)
        lib.settings.pause_seconds = 0
        for tag in ("A","B"):
            f = tmp_path / (tag + ".txt")
            f.write_text(tag)
            lib.templates.save(Template(tag,tag+" {name}", "<p>"+tag+" {name}</p>",[str(f)]))
        lib.contacts.save(ContactList("Team", [Contact("ana@example.com","Ana"),Contact("bob@example.com","Bob")]))
        w = window(qtbot,lib)
        page = w.compose
        page.list_box.setCurrentIndex(1)
        page.mix.setChecked(True)
        assert not page.send_button.isEnabled()
        for i in range(2):
            page.pool.item(i).setCheckState(Qt.CheckState.Checked)
        assert page.send_button.isEnabled()
        choices=iter([0,1])
        monkeypatch.setattr("maildesk.ui.compose_page.random.choice",lambda seq:seq[next(choices)])
        def preview(d):
            assert "A Ana" in d.head.text() and "A.txt" in d.files.text()
            d.choose.setCurrentIndex(1)
            assert "B Bob" in d.head.text() and "B.txt" in d.files.text()
        monkeypatch.setattr(dialogs.PreviewDialog,"exec",preview)
        page._preview()
        page._preview()
        monkeypatch.setattr("maildesk.ui.compose_page.ask", lambda *a: True)
        def send(d):
            d.wait()
            QApplication.processEvents()
        monkeypatch.setattr(dialogs.SendDialog,"exec",send)
        page._send_test()
        page._send()
        assert [str(m["Subject"]) for _,m in handler.messages] == ["[Test] A Ana","A Ana","B Bob"]
        assert [next(m.iter_attachments()).get_filename() for _,m in handler.messages]==["A.txt","A.txt","B.txt"]
        assert len(lib.history.sends()) == 2
        assert sum(x.sent for x in lib.history.sends()) == 2
    finally:
        controller.stop()

def test_minutes_and_seconds(qtbot, lib):
    from maildesk.settings import load_settings
    w = window(qtbot, lib)
    prefs = w.settings
    for idx, value, seconds in [(0, 3610, 3610), (1, 125.5, 7530)]:
        prefs.pause_unit.setCurrentIndex(idx)
        prefs.pause.setValue(value)
        prefs._save_prefs()
        saved = load_settings(lib.root / "settings.json")
        assert saved.pause_seconds == seconds
        assert saved.pause_unit == prefs.pause_unit.currentData()
        other = window(qtbot, lib)
        assert other.settings.pause.value() == value
        assert other.settings.pause_unit.currentIndex() == idx


@pytest.mark.parametrize("unit,period", [(0,7200),(1,172800)])
def test_repeat_rounds(qtbot,lib,monkeypatch,unit,period):
    controller, handler, port = start()
    try:
        lib.accounts.save(Account(email=USER, host="127.0.0.1", port=port, security="none"),password=PASSWORD)
        lib.settings.pause_seconds=0
        monkeypatch.setattr("maildesk.ui.compose_page.ask",lambda *a:True)
        now=[1800000000]
        monkeypatch.setattr("maildesk.ui.compose_page.time",lambda:now[0])
        w=window(qtbot,lib)
        page=w.compose
        page.extra.setText("a@example.com,b@example.com")
        page.editor.subject.setText("Original")
        page.editor.body.setPlainText("First")
        assert not page.repeat.isChecked()
        page.repeat.setChecked(True)
        page.units.setCurrentIndex(unit)
        page.period.setValue(2)
        page.rounds.setValue(2)
        page._send()
        assert len(handler.messages)==2
        assert page.scheduled.due==now[0]+period
        assert not page.scheduled.job.password
        page.editor.subject.setText("Changed")
        page.extra.setText("c@example.com")
        now[0]+=period-1
        page._tick()
        assert len(handler.messages)==2
        now[0]+=1
        page._tick()
        assert len(handler.messages)==4 and page.scheduled.remaining==1
        now[0]+=period*3
        page._tick()
        assert len(handler.messages)==6 and not page.timer.isActive()
        assert all(msg["Subject"]=="Original" for _,msg in handler.messages)
        assert [tos[0] for tos,_ in handler.messages]==["a@example.com","b@example.com"]*3
        assert len(lib.history.sends())==3
        page.repeat.setChecked(True)
        page.rounds.setValue(0)
        page._send()
        now[0]+=period
        page._tick()
        assert page.timer.isActive() and len(handler.messages)==8
        page.cancel_button.click()
        now[0]+=period
        page._tick()
        assert not page.scheduled and len(handler.messages)==8
    finally:
        controller.stop()

def test_timer_limit(qtbot,lib,monkeypatch):
    from maildesk.ui.compose_page import Schedule, Job
    account=Account(email=USER,host="127.0.0.1",port=1000,security="none")
    lib.accounts.save(account,password=PASSWORD)
    lib.settings.daily_limit=1
    page=window(qtbot,lib).compose
    page.scheduled=Schedule(Job(account,"",[Contact("ana@example.com"),Contact("bob@example.com")],"A","B"),{},{},3600,1)
    notices=[]
    monkeypatch.setattr("maildesk.ui.compose_page.warn",lambda *args:notices.append(args))
    page._tick()
    assert not page.scheduled and len(notices)==1 and "daily limit" in notices[0][-1]

def test_fourteen_recipients_five_models(qtbot, lib, monkeypatch):
    from PySide6.QtCore import Qt
    from collections import Counter
    import random
    rng = random.Random(42)
    monkeypatch.setattr("maildesk.ui.compose_page.random.choice",rng.choice)
    for tag in "ABCDE":
        lib.templates.save(Template(tag, tag+" {name}", "<p>"+tag+"</p>"))
    people = [Contact(f"person{i}@example.com",f"Pessoa {i}") for i in range(14)]
    w=window(qtbot,lib)
    page=w.compose
    page.mix.setChecked(True)
    for i in range(5):
        page.pool.item(i).setCheckState(Qt.CheckState.Checked)
    for _ in range(100):
        page.draws.clear()
        sample=page._plan(people[:1])
        plan=page._plan(people)
        names=[m.name for m in plan.values()]
        assert sample[people[0].email].name==names[0]
        assert sorted(Counter(names).values())==[2,3,3,3,3]
        assert all(a!=b for a,b in zip(names,names[1:]))
        assert len(set(names[:5]))==len(set(names[5:10]))==5
        assert page._plan(people)==plan
    assert page._plan(people[::-1])==page._plan(people[::-1])


def test_countdown_shows_next_template(qtbot, lib):
    from maildesk.sender import Job
    controller,handler,port=start()
    try:
        set_language("pt_BR")
        w=window(qtbot,lib)
        contacts=[Contact("a@example.com"),Contact("b@example.com")]
        job=Job(Account(email=USER,host="127.0.0.1",port=port,security="none"),PASSWORD,contacts,"A","Texto",pause=3,
                variants={"b@example.com":("B","Texto B",[])},model_names={"a@example.com":"Modelo A","b@example.com":"Modelo B"})
        d=dialogs.SendDialog(w,job,theme="light",on_result=lambda r:None)
        qtbot.addWidget(d)
        d.show()
        qtbot.waitUntil(lambda: d.table.rowCount()==1,timeout=6000)
        assert d.countdown.text().endswith("Modelo B")
        assert "00:00:" in d.countdown.text()
        assert d.table.item(0,2).text()=="Modelo A"
        qtbot.waitUntil(lambda:not d.running,timeout=10000)
        d.wait()
        assert d.table.item(1,2).text()=="Modelo B"
        assert d.countdown.isHidden()
        assert [str(m["Subject"]) for _,m in handler.messages]==["A","B"]
    finally:
        controller.stop()

def test_provider_buttons_and_eye(qtbot,lib,monkeypatch):
    from PySide6.QtGui import QDesktopServices
    from PySide6.QtWidgets import QLineEdit
    from maildesk.ui.providers import PERSONAL
    set_language("pt_BR")
    w=window(qtbot,lib)
    page=w.settings
    urls=[]
    monkeypatch.setattr(QDesktopServices,"openUrl",lambda u:urls.append(u.toString()) or True)
    page.password.setText("abcd efgh ijkl mnop")
    assert page._typed_password()=="abcdefghijklmnop"
    assert page.password.echoMode()==QLineEdit.EchoMode.Password
    page.eye.trigger()
    assert page.password.echoMode()==QLineEdit.EchoMode.Normal
    page.eye.trigger()
    assert page.password.echoMode()==QLineEdit.EchoMode.Password
    page.eye.trigger()
    for domain,provider,url in [
        ("yahoo.com.br","Yahoo","https://login.yahoo.com/account/security"),
        ("zoho.com","Zoho","https://accounts.zoho.com/home#security"),
        ("gmail.com","Gmail","https://myaccount.google.com/apppasswords")]:
        page.email.setText("user@"+domain)
        page._guess_provider()
        assert not page.password.text() and page.password.echoMode()==QLineEdit.EchoMode.Password
        assert page.provider.currentData()==provider
        assert page.help_button.toolTip()
        page.provider_action.click()
        assert urls[-1]==url
    page.email.setText("user@hotmail.com")
    page._guess_provider()
    assert page.provider.currentData()==PERSONAL
    assert page.password.isHidden() and page.host.isHidden()
    assert page.host.text()=="smtp-mail.outlook.com"
    page.provider_action.click()
    assert "ID" in page.status.text()
    page.provider.setCurrentIndex(page.provider.findData("Microsoft 365"))
    assert page.host.text()=="smtp.office365.com"
    page.provider.setCurrentIndex(page.provider.findData("Gmail"))
    assert not page.password.isHidden() and not page.host.isHidden()


def test_microsoft_flow_mock(qtbot,lib,monkeypatch):
    from maildesk import microsoft
    from maildesk.ui import settings_page
    from unittest.mock import Mock
    w=window(qtbot,lib)
    page=w.settings
    page.email.setText("test@outlook.com")
    page._guess_provider()
    page.client_id.setText("12345678-1234-1234-1234-123456789012")
    mock=Mock()
    monkeypatch.setattr(microsoft,"sign_in",mock)
    monkeypatch.setattr(settings_page,"connect",Mock())
    monkeypatch.setattr(settings_page,"run_later",lambda fn,done,failed:done(fn()))
    page.provider_action.click()
    assert mock.call_count==1
    assert lib.accounts.load().client_id==page.client_id.text()
    assert page.disconnect_button.isHidden()==False
    monkeypatch.setattr(settings_page,"ask",lambda *a:True)
    monkeypatch.setattr(microsoft,"disconnect",Mock())
    page.disconnect_button.click()
    assert not lib.accounts.load().email
