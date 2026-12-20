"""Provider-specific guidance, with fixed links to official account pages."""
from .i18n import language

PERSONAL = "Outlook / Microsoft 365"
MS = (PERSONAL, "Microsoft 365")
CUSTOM = "Other (your company's server)"
LINKS = {
    "Gmail": "https://myaccount.google.com/apppasswords",
    "Yahoo": "https://login.yahoo.com/account/security",
    "Zoho": "https://accounts.zoho.com/home#security",
    "Zoho Pro": "https://accounts.zoho.com/home#security",
}
HELP = {
    "Gmail": (
        "Enable 2-Step Verification. Create an app password named MailDesk, paste the 16 characters, test and save.",
        "Ative a verificação em duas etapas. Crie uma senha de app com o nome MailDesk. Cole os 16 caracteres, teste a conexão e salve. Os espaços serão removidos.",
        "فعّل التحقق بخطوتين، وأنشئ كلمة مرور تطبيق باسم MailDesk. الصق الرموز الستة عشر ثم اختبر الاتصال واحفظ."),
    "Yahoo": (
        "In Account Security, find External connections and Create app password. Enter MailDesk, generate the password, paste it here, test and save.",
        "Em Segurança da conta, procure Conexões externas e Criar senha de aplicativo. Digite MailDesk e gere a senha. Cole aqui, teste a conexão e salve.",
        "في أمان الحساب اختر الاتصالات الخارجية ثم إنشاء كلمة مرور للتطبيق. اكتب MailDesk والصق كلمة المرور ثم اختبر واحفظ."),
    "Zoho": (
        "In Security, select Application-Specific Passwords and generate one for MailDesk. Paste it here. Choose Zoho Pro for paid organizations. For a regional server, use Other.",
        "Em Segurança, abra Senhas específicas de aplicativo e gere uma para o MailDesk. Cole aqui e teste. Para organizações pagas use Zoho Pro. Se sua região usar outro servidor, escolha Outro e informe os dados do Zoho.",
        "في الأمان أنشئ كلمة مرور للتطبيق والصقها هنا. اختر Zoho Pro للمؤسسات المدفوعة أو خادماً آخر للمنطقة."),
    "Microsoft": (
        "Enter your primary address and sign in through the browser. Confirm permission to send via SMTP. For initial setup register a public desktop app in Microsoft Entra for personal and work accounts, redirect http://localhost, delegated SMTP.Send. Use only the Application (client) ID. Microsoft 365 may require the administrator to enable SMTP AUTH.",
        "Informe o e-mail principal. Entre pelo navegador e autorize o envio. Na primeira configuração, registre no Microsoft Entra um aplicativo público para computador com contas pessoais e corporativas, retorno http://localhost e permissão delegada SMTP.Send. Use somente o ID do aplicativo (cliente). No Microsoft 365, o administrador pode precisar habilitar SMTP AUTH.",
        "أدخل البريد الأساسي وسجل الدخول في المتصفح. سجل تطبيق سطح مكتب في Microsoft Entra للحسابات الشخصية وحسابات العمل مع http://localhost وإذن SMTP.Send. أدخل معرف التطبيق فقط."),
    CUSTOM: (
        "Enter the server, port and encryption provided by your mail administrator. Use the SMTP password for that server only.",
        "Informe o servidor, a porta e a criptografia indicados pelo provedor. Use apenas a senha SMTP desse servidor. Deixe Usuário vazio se for igual ao e-mail.",
        "أدخل الخادم والمنفذ والتشفير وكلمة مرور SMTP حسب تعليمات مزود البريد."),
}


SPANISH_HELP = {
    "Gmail": "Activa la verificación en dos pasos. Crea una contraseña de aplicación llamada MailDesk, pega los 16 caracteres, prueba la conexión y guarda.",
    "Yahoo": "En Seguridad de la cuenta, busca Conexiones externas y Crear contraseña de aplicación. Escribe MailDesk, genera la contraseña, pégala aquí, prueba la conexión y guarda.",
    "Zoho": "En Seguridad, abre Contraseñas específicas de aplicación y genera una para MailDesk. Pégala aquí y prueba la conexión. Para organizaciones de pago usa Zoho Pro.",
    "Microsoft": "Introduce la dirección principal, inicia sesión en el navegador y autoriza el envío. Usa el ID de cliente y la autorización SMTP.Send de Microsoft.",
    CUSTOM: "Introduce el servidor, el puerto y el cifrado indicados por tu proveedor. Usa únicamente la contraseña SMTP de ese servidor.",
}
FRENCH_HELP = {
    "Gmail": "Activez la validation en deux étapes. Créez un mot de passe d’application nommé MailDesk, collez les 16 caractères, testez la connexion et enregistrez.",
    "Yahoo": "Dans la sécurité du compte, ouvrez les connexions externes et créez un mot de passe d’application. Saisissez MailDesk, générez le mot de passe, collez-le ici, testez puis enregistrez.",
    "Zoho": "Dans Sécurité, ouvrez les mots de passe spécifiques aux applications et créez-en un pour MailDesk. Collez-le ici et testez la connexion. Utilisez Zoho Pro pour les organisations payantes.",
    "Microsoft": "Saisissez l’adresse principale, connectez-vous dans le navigateur et autorisez l’envoi. Utilisez l’ID client et l’autorisation SMTP.Send de Microsoft.",
    CUSTOM: "Saisissez le serveur, le port et le chiffrement fournis par votre fournisseur. Utilisez uniquement le mot de passe SMTP de ce serveur.",
}
GERMAN_HELP = {
    "Gmail": "Aktivieren Sie die Bestätigung in zwei Schritten. Erstellen Sie ein App-Passwort namens MailDesk, fügen Sie die 16 Zeichen ein, testen Sie die Verbindung und speichern Sie.",
    "Yahoo": "Öffnen Sie in der Kontosicherheit die externen Verbindungen und erstellen Sie ein App-Passwort. Geben Sie MailDesk ein, erzeugen Sie das Passwort, fügen Sie es hier ein und speichern Sie.",
    "Zoho": "Öffnen Sie unter Sicherheit die anwendungsspezifischen Passwörter und erstellen Sie eines für MailDesk. Fügen Sie es hier ein und testen Sie die Verbindung.",
    "Microsoft": "Geben Sie die primäre Adresse ein, melden Sie sich im Browser an und erlauben Sie den Versand. Verwenden Sie die Client-ID und die SMTP.Send-Berechtigung.",
    CUSTOM: "Geben Sie Server, Port und Verschlüsselung Ihres Anbieters ein. Verwenden Sie ausschließlich das SMTP-Passwort dieses Servers.",
}
ARABIC_HELP = {
    "Gmail": "فعّل التحقق بخطوتين. أنشئ كلمة مرور تطبيق باسم MailDesk، والصق الرموز الستة عشر، ثم اختبر الاتصال واحفظ.",
    "Yahoo": "من أمان الحساب افتح الاتصالات الخارجية وأنشئ كلمة مرور تطبيق. اكتب MailDesk، أنشئ كلمة المرور، الصقها هنا ثم اختبر واحفظ.",
    "Zoho": "من الأمان افتح كلمات المرور الخاصة بالتطبيقات وأنشئ كلمة مرور لـ MailDesk. الصقها هنا واختبر الاتصال.",
    "Microsoft": "أدخل العنوان الأساسي وسجّل الدخول عبر المتصفح واسمح بالإرسال. استخدم معرّف العميل وصلاحية SMTP.Send.",
    CUSTOM: "أدخل الخادم والمنفذ والتشفير الذي يحدده مزود البريد. استخدم كلمة مرور SMTP الخاصة بهذا الخادم فقط.",
}
ITALIAN_HELP = {
    "Gmail": "Attiva la verifica in due passaggi. Crea una password per l’app chiamata MailDesk, incolla i 16 caratteri, prova la connessione e salva.",
    "Yahoo": "Nella sicurezza dell’account apri le connessioni esterne e crea una password per l’app. Inserisci MailDesk, genera la password, incollala qui, prova e salva.",
    "Zoho": "In Sicurezza apri le password specifiche per le app e creane una per MailDesk. Incollala qui e prova la connessione.",
    "Microsoft": "Inserisci l’indirizzo principale, accedi dal browser e autorizza l’invio. Usa l’ID client e il permesso SMTP.Send.",
    CUSTOM: "Inserisci server, porta e cifratura indicati dal provider. Usa esclusivamente la password SMTP di questo server.",
}
RUSSIAN_HELP = {
    "Gmail": "Включите двухэтапную проверку. Создайте пароль приложения MailDesk, вставьте 16 символов, проверьте соединение и сохраните.",
    "Yahoo": "В настройках безопасности откройте внешние подключения и создайте пароль приложения. Введите MailDesk, создайте пароль, вставьте его и сохраните.",
    "Zoho": "В разделе безопасности откройте пароли для приложений и создайте пароль для MailDesk. Вставьте его здесь и проверьте соединение.",
    "Microsoft": "Введите основной адрес, войдите через браузер и разрешите отправку. Используйте идентификатор клиента и разрешение SMTP.Send.",
    CUSTOM: "Введите сервер, порт и шифрование, указанные провайдером. Используйте только SMTP-пароль этого сервера.",
}
JAPANESE_HELP = {
    "Gmail": "2段階認証を有効にしてください。MailDeskという名前のアプリパスワードを作成し、16文字を貼り付けて接続をテストし、保存します。",
    "Yahoo": "アカウントのセキュリティで外部接続を開き、アプリパスワードを作成します。MailDeskと入力し、生成したパスワードを貼り付けて保存します。",
    "Zoho": "セキュリティでアプリ固有のパスワードを開き、MailDesk用に作成します。ここに貼り付けて接続をテストしてください。",
    "Microsoft": "主なメールアドレスを入力し、ブラウザーでサインインして送信を許可します。クライアントIDとSMTP.Send権限を使用します。",
    CUSTOM: "プロバイダーが指定したサーバー、ポート、暗号化方式を入力してください。このサーバー専用のSMTPパスワードを使用します。",
}


def guide(provider):
    key = "Microsoft" if provider in MS else "Zoho" if provider == "Zoho Pro" else provider
    if language() == "es":
        return SPANISH_HELP[key]
    if language() == "fr":
        return FRENCH_HELP[key]
    if language() == "de":
        return GERMAN_HELP[key]
    if language() == "ar":
        return ARABIC_HELP[key]
    if language() == "it":
        return ITALIAN_HELP[key]
    if language() == "ru":
        return RUSSIAN_HELP[key]
    if language() == "ja":
        return JAPANESE_HELP[key]
    return HELP[key][{"pt_BR": 1, "ar": 2}.get(language(), 0)]
