"""Microsoft desktop sign-in. Only the MSAL cache handles refresh tokens."""
from uuid import UUID
from .store import data_dir

SCOPES = ["https://outlook.office.com/SMTP.Send"]
HOSTS = ("smtp-mail.outlook.com", "smtp.office365.com")


class SignInError(Exception):
    pass


def client(account):
    import msal
    from msal_extensions import FilePersistenceWithDataProtection, PersistedTokenCache
    if account.host not in HOSTS or account.port != 587 or account.security != "starttls":
        raise SignInError("Invalid Microsoft server.")
    app_id = str(UUID(account.client_id))
    store = FilePersistenceWithDataProtection(str(data_dir() / ("msal-" + app_id + ".bin")))
    return msal.PublicClientApplication(app_id, authority="https://login.microsoftonline.com/common",
                                        token_cache=PersistedTokenCache(store), timeout=20)


def sign_in(account):
    app = client(account)
    result = app.acquire_token_interactive(scopes=SCOPES, login_hint=account.email,
                                           prompt="select_account", timeout=180)
    if not result.get("access_token"):
        raise SignInError("Microsoft did not authorize access. Check the app ID and permissions.")
    if not app.get_accounts(username=account.email):
        raise SignInError("Use the primary address of the selected Microsoft account.")


def authorize(server, account):
    app = client(account)
    users = app.get_accounts(username=account.email)
    result = app.acquire_token_silent(SCOPES, account=users[0]) if users else None
    if not result or not result.get("access_token"):
        raise SignInError("Sign in with Microsoft again.")
    value = "user=" + account.email + "\x01auth=Bearer " + result["access_token"] + "\x01\x01"
    server.auth("XOAUTH2", lambda challenge=None: value if challenge is None else "")


def disconnect(account):
    app = client(account)
    for user in app.get_accounts(username=account.email):
        app.remove_account(user)
