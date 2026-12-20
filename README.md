# MailDesk — edição brasileira

Aplicativo gráfico para Windows que personaliza e envia e-mails individuais a partir de listas de contatos. Inclui modelos, anexos, provedores SMTP, agendamento de campanhas e histórico local.

![Tela de composição de mensagem do MailDesk](docs/screenshots/compose.png)

## Créditos e licença

- **SaiSkipper** — desenvolvimento do [MailDesk original](https://github.com/SaiSkipper/maildesk).
- **Uerbison** — adaptação brasileira e melhorias desta edição.

Esta edição deriva da [revisão 774318e](https://github.com/SaiSkipper/maildesk/tree/774318ea4ce8d27164cc93476dbdc6bd5e74f892) e mantém a licença MIT. Consulte [LICENSE](LICENSE).

## Funcionalidades

- Interface em português (Brasil), inglês, árabe, espanhol, francês, italiano, alemão, holandês, russo, japonês, chinês e turco.
- Importação de contatos de Excel, CSV ou texto. Colunas adicionais podem ser usadas como campos personalizados, por exemplo `{name}`, `{first_name}` e `{company}`.
- Envio de uma cópia individual para cada destinatário.
- Modelos reutilizáveis, com assunto, corpo e anexos próprios.
- Sorteio de modelos por contato: os modelos selecionados são embaralhados e usados antes de repetir. A prévia mostra a atribuição de cada pessoa.
- Pré-visualização da mensagem e envio de teste para a conta remetente.
- Intervalo configurável entre mensagens, em segundos ou minutos, e limite diário de envio.
- Campanhas com janela de horário, dias da semana e datas de início e término.
- Ciclos repetidos da lista em intervalos configuráveis de horas ou dias, enquanto o aplicativo permanece aberto.
- Histórico por envio e por modelo, com falhas e contatos não enviados; exportação para Excel.
- Gmail, Yahoo, Zoho, Outlook/Microsoft 365 e servidor SMTP personalizado. A autenticação Microsoft requer configurar um aplicativo público no Microsoft Entra.
- Senhas de aplicativo guardadas no Gerenciador de Credenciais do Windows, não nos arquivos de configuração.

## Baixar e abrir

Quando houver versões compiladas, baixe os arquivos pela aba **Releases** do repositório:

- **One-folder:** abra `MailDesk.exe` dentro da pasta `MailDesk`. Mantenha a pasta `_internal` ao lado do executável; os dois são necessários.
- **One-file:** abra `MailDeskOneFile.exe`. É um único arquivo e pode demorar mais para iniciar.

Extraia a versão one-folder por completo antes de abrir o aplicativo. Não mova o executável para fora da pasta extraída.

## Primeiro envio de teste

1. Abra **Configurações**, escolha o provedor e consulte as instruções no ícone de informação. Use a autenticação exigida pelo provedor; por exemplo, Gmail normalmente requer uma senha de app quando o login por senha é usado.
2. Em **Contatos**, importe uma planilha com colunas como `Nome` e `Email`. Para o primeiro teste, use apenas endereços de teste ou contatos que autorizaram o recebimento.
3. Em **Nova mensagem**, escreva o assunto e o corpo. Use `{name}` para o nome completo ou `{first_name}` para o primeiro nome. Colunas adicionais podem ser inseridas como campos personalizados.
4. Selecione os destinatários e, se quiser, escolha um modelo salvo. Confira a prévia, incluindo os anexos.
5. Use **Enviar teste para mim** e verifique a mensagem recebida antes de iniciar o envio real.
6. Confirme destinatários, conteúdo e anexos antes de enviar.

### Modelos e anexos

Crie e gerencie modelos em **Modelos** ou salve uma mensagem como modelo. Cada modelo pode ter seus próprios anexos. Para distribuir modelos entre os contatos, selecione pelo menos dois modelos completos e ative **Sortear modelos salvos por contato**. A prévia mostra qual modelo será usado para cada pessoa; confira novamente depois de alterar a lista ou os modelos.

### Intervalos e campanhas recorrentes

Em **Configurações > Envio**, configure o intervalo, o limite diário, a janela de horário e os dias permitidos. Na tela **Nova mensagem**, configure as datas da campanha e, se necessário, marque **Repetir para toda a lista a cada** e escolha o intervalo em horas ou dias.

A contagem da próxima rodada começa quando a rodada anterior termina. Repetições adicionais são contadas além do envio inicial; o valor zero significa repetir até cancelar. Uma campanha recorrente usa a mesma lista e configuração da primeira rodada. Mantenha o MailDesk aberto e o computador ligado. Após uma suspensão, o aplicativo executa no máximo uma rodada vencida, sem acumular rodadas. Consulte **Histórico** para acompanhar resultados; falhas podem cancelar a repetição.

### Limitações atuais de campanhas

O aplicativo não mantém automaticamente uma fila contínua de contatos pendentes para continuar em outros dias após fechar ou reiniciar o programa. O limite diário impede o início de um envio acima da quantidade restante do dia, mas não existe nesta edição uma memória persistente que divida automaticamente uma lista inteira em várias sessões e retome exatamente de onde parou.

Por isso, uma lista não deverá ser descrita como uma automação ininterrupta de vários dias. Para grandes listas, organize os contatos em grupos menores, acompanhe o histórico e configure novos envios dentro do limite permitido pelo provedor.

Para instruções detalhadas de provedores, autenticação, cancelamento e agendamento, consulte o [guia de uso em português](LEIAME-BR.txt).

## Onde os dados ficam

No Windows, os dados do aplicativo ficam por padrão em `%APPDATA%\MailDesk`:

- `contacts.json` — listas de contatos.
- `templates.json` — modelos e anexos associados.
- `settings.json` — preferências de envio e interface.
- `account.json` — dados da conta, sem a senha de aplicativo.
- `history.db` e `campaigns.db` — histórico e campanhas.

As senhas de aplicativo são armazenadas no Gerenciador de Credenciais do Windows. O cache de autenticação Microsoft é mantido localmente. Não inclua esses dados, listas reais de contatos, anexos privados ou arquivos de autenticação no repositório.

## Desenvolvimento

Requisitos: Windows, Git e Python 3.10 ou superior (conforme `pyproject.toml`). Execute os comandos no PowerShell, na raiz do projeto:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m maildesk
```

### Testes

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Os testes de envio usam um servidor local; o teste de autenticação Microsoft simula a autorização.

### Compilar executáveis

Instale as ferramentas de compilação e gere uma das versões:

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller platformdirs
.\.venv\Scripts\python.exe -m PyInstaller MailDeskBR.spec
.\.venv\Scripts\python.exe -m PyInstaller MailDeskOneFile.spec
```

A compilação one-folder gera `dist\MailDesk\MailDesk.exe` e `dist\MailDesk\_internal`. A compilação one-file gera `dist\MailDeskOneFile.exe`. Para publicar binários, anexe os arquivos gerados a uma **Release** do GitHub.

## Estrutura

- `src/maildesk/` — código do aplicativo.
- `tests/` — testes automatizados.
- `docs/` — documentação de design e capturas de tela.
- `release/` — versões compiladas preparadas para anexar às Releases.
- `LEIAME-BR.txt` — guia de uso detalhado em português.

## Privacidade e uso responsável

Use o MailDesk somente com pessoas que autorizaram receber as mensagens. Respeite os termos e limites do provedor, a legislação aplicável e os pedidos de descadastramento. Nunca publique senhas, tokens, arquivos OAuth, planilhas com dados pessoais, histórico real de envios ou configurações com credenciais.
