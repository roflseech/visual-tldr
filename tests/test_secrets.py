"""Passwords and keys must not reach a page, and what only sounds like one must stay readable."""
import json
import unittest

from helpers import Case

from vizlib.hide import HIDDEN, hide_lines, hide_value

# The keys are put together here, so that no scanner takes these lines for real ones.
GITHUB, AWS, JWT, NPM = 'gh' + 'p_abcdefghijklmnopqrstuvwxyz0123456789', 'AK' + 'IAQWERTYUIOPASDFGH', 'ey' + 'JhbGciOiJIUzI1NiJ9.ey' + 'JzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N', 'np' + 'm_abc'
KEY, END = '-----BEGIN ' + 'RSA PRIVATE KEY-----', '-----END ' + 'RSA PRIVATE KEY-----'

HIDE = [  # (path, line) whose secret has to go
    ('app/config.yml', 'password: hunter2'), ('app/config.yml', '  db_password: "hunter2"'), ('app/config.yml', '  apiKey: abc-def'), ('docker-compose.yml', '      - POSTGRES_PASSWORD=hunter2'), ('docker-compose.yml', '      POSTGRES_PASSWORD: hunter2'),
    ('Dockerfile', 'ENV API_KEY=abc123'), ('deploy.sh', 'export API_TOKEN=abc123'), ('deploy.sh', 'curl -u x --password hunter2 https://a.b'), ('deploy.sh', 'curl -H "Authorization: Bearer abcdef0123456789abcdef"'),
    ('.npmrc', f'//registry.npmjs.org/:_authToken={NPM}'), ('.npmrc', '_auth=YWJjOmRlZg=='), ('.env', 'DB=hunter2'), ('.env', 'A="hunter2 and more"'), ('.env.production', 'NAME=hunter2'), ('conf/prod.env', 'X=hunter2'),
    ('src/a.py', 'PASSWORD = "hunter2"'), ('src/a.py', 'password: str = "hunter2"'), ('src/a.py', 'config["password"] = "hunter2"'), ('src/a.py', 'API_KEY = "a1b2c3d4e5f6"'), ('src/a.ts', 'const apiKey: string = "a1b2c3d4e5f6";'),
    ('src/a.ts', 'const u = "postgres://app:hunter2@db.host/x"'), ('src/a.php', "define('DB_PASSWORD', 'hunter2');"), ('src/a.rb', ":password => 'hunter2'"), ('src/A.java', '.password("hunter2")'), ('src/a.go', f'token := "{GITHUB}"'), ('src/a.ts', f"const id = '{AWS}'"),
    ('src/a.js', 'if (password === "hunter2") {'), ('web.config', '<add key="ApiKey" value="hunter2"/>'), ('pom.xml', '<password>hunter2</password>'), ('main.tf', 'db_password = "hunter2"'), ('src/a.py', f'x = "{JWT}"'),
    ('credentials.json', '  "private_key_id": "hunter2",'), ('credentials.json', '    "hunter2",'), ('.netrc', 'machine a login b password hunter2'), ('.git-credentials', 'https://hunter2.host'), ('ops/aws-credentials.ini', 'x hunter2'), ('.kube/config', '- hunter2'), ('ops/kubeconfig.yaml', '- hunter2'), ('README.md', 'Call it with `password="hunter2"`')]
KEEP = [  # lines that have to stay as they are
    ('.github/workflows/a.yml', '      id-token: write # for signing'), ('.github/workflows/a.yml', '    secrets: inherit'), ('package.json', '"pbkdf2-password": "1.2.1",'), ('package.json', '"@inquirer/password": "^5.2.2",'), ('a/lock.json', '"node_modules/@octokit/auth-token": {'),
    ('src/a.ts', 'const clientKey = `client:${clientId}`;'), ('README.md', '`isValidToken`, `base64UrlToBytes`'), ('README.md', 'ecto://USER:PASS@HOST/DB'), ('src/a.ts', "['http://example.com:8125#a:b@c']"), ('src/a.rb', "session_key: '_session'"), ('src/a.py', 'password="test"'),
    ('app/config.yml', 'password: ${DB_PASSWORD}'), ('app/config.yml', 'token: ${{ secrets.GITHUB_TOKEN }}'), ('app/config.yml', 'max_tokens: 4096'), ('app/config.yml', 'tokenizer: cl100k_base'), ('app/config.yml', 'secretName: my-tls'), ('app/config.yml', 'key: value'),
    ('app/config.yml', 'url: https://example.com:8080/@scope/x'), ('app/config.yml', 'password: ""'), ('app/config.yml', 'passwordRequired: true'), ('locales/de.json', '"password": "Passwort"'), ('locales/de.json', '"token": "Zeichen der Macht"'),
    ('src/a.ts', "grantType: 'refresh_token',"), ('src/a.ts', "const TOKEN_HEADER = 'X-Auth-Token';"), ('src/a.ts', "token: 'refresh_token',"), ('src/a.ts', "password: 'Password must have 8 characters',"), ('src/a.ts', "const token = await read('token');"), ('src/a.ts', "const STORAGE_KEY = 'app.state.v2';"),
    ('src/a.ts', "f(token, 'a1b2c3d4e5f6')"), ('src/a.ts', "credentials: 'include'"), ('src/a.py', 'token = tokenize("a1b2c3d4")[0]'), ('src/a.py', 'password = os.environ["DB_PASSWORD"]'), ('src/a.py', 'secret = "changeme"'), ('src/a.ts', "tokenType = 'urn:ietf:params:oauth:token-type:access_token'"),
    ('.env', 'PORT=3000'), ('.env', 'DEBUG=true'), ('.env', '# a comment about hunting'), ('.env', ''), ('.env.example', 'DB=postgres'), ('package.json', '"auth": "node auth.js"'), ('package.json', '"keywords": ["token"]'), ('README.md', 'Token: the thing that you get'), ('src/a.ts', 'import { token } from "./token";'), ('src/A.cs', 'JToken t = o.SelectToken("$..[?(@.price<10)]");')]


class Lines(unittest.TestCase):
    def test_what_has_to_go(self):
        for path, line in HIDE:
            with self.subTest(path=path, line=line):
                told = hide_lines(path, [line])[0]
                self.assertIn(HIDDEN, told)
                self.assertNotIn('hunter2', told)

    def test_what_has_to_stay(self):
        for path, line in KEEP:
            with self.subTest(path=path, line=line):
                self.assertEqual(hide_lines(path, [line]), [line])

    def test_more_than_one_line(self):
        for path, lines, wanted in (
                ('k8s/a.yaml', ['- name: DB_PASSWORD', '  value: hunter2', '- name: MODE', '  value: dark'], ['- name: DB_PASSWORD', f'  value: {HIDDEN}', '- name: MODE', '  value: dark']),
                ('a.pem', [KEY, 'abc', 'def', END, 'rest'], [KEY, HIDDEN, HIDDEN]),
                ('src/a.py', [f'K = """{KEY}', 'MIIEvQIBADANBgkqhkiG9w0BAQ', END + '"""', 'x = 1'], [f'K = """{KEY}', HIDDEN, END + '"""', 'x = 1']),
                ('src/a_test.py', [f'assert "{KEY}" in text', 'server.close()', 'x = 1'], [f'assert "{KEY}" in text', 'server.close()', 'x = 1'])):
            with self.subTest(path=path):
                self.assertEqual(hide_lines(path, lines)[:len(wanted)], wanted)

    def test_values(self):
        self.assertEqual(hide_value('timeout', 30, 'a.yml'), 30)
        self.assertEqual(hide_value('password', ['hunter2', 'test'], 'a.yml'), [HIDDEN, 'test'])


class Written(Case):
    """Nothing of a changed password in what `diff` prints, in what it writes, or in the page."""
    BEFORE = {'.env': 'DB_PASSWORD=old-hunter2\nPORT=3000\n', '.npmrc': '//registry.npmjs.org/:_authToken=old-hunter2\n', 'config/app.yml': 'server:\n  password: old-hunter2\n  timeout: 30\n', 'src/mail.py': 'SMTP_PASSWORD = "old-hunter2"\n\n\ndef send():\n    return SMTP_PASSWORD\n'}

    def test_a_changed_password(self):
        self.commit(self.BEFORE, 'before')
        self.commit({p: x.replace('old-hunter2', 'new-hunter2').replace('30\n', '60\n') for p, x in self.BEFORE.items()}, 'after')
        told = self.viz('diff', '--commit', 'HEAD', '--out', 'out')
        self.write({'out/report.json': json.dumps({'title': 'New passwords', 'chapters': [{'title': 'Mail', 'views': [{'view': 'code', 'code': 'src/mail.py:1'}, {'view': 'diff', 'code': 'app.yml:1-3'}]}]})})
        told += self.viz('build', 'out', '--quick')
        told += self.viz('scan', '--name', 'All', '--all')
        for file in [*(self.root / 'out').iterdir(), *(self.root / 'visual-briefs' / 'all').iterdir()]:
            told += file.read_text(encoding='utf-8')
        self.assertNotIn('hunter2', told)
        d = self.json('out/changes.json')
        rows = {(v['path'], v['label']): (v['before'], v['after']) for v in d['values']}
        self.assertEqual(rows['config/app.yml', 'timeout'], (30, 60))
        self.assertIn('config/app.yml', {p for p, label in rows if 'password' in label.lower()} | {f['path'] for f in d['files']})
        found = {f['title']: f['places'] for f in d['findings']}
        self.assertEqual(found['1 line with a password or a key'], [['src/mail.py', 1, 1]])  # "new-hunter2" in the settings is a simple one
        self.assertIn('Secrets that live in the repository', found)

    def test_wherever_it_stands(self):
        """In a block that is new as a whole, in a list, beside its name, in the address of a package, in the title of a commit: the value never shows."""
        self.commit({'app.yml': 'mode: dark\n', 'package.json': '{"name": "a", "dependencies": {"b": "1.0.0"}}\n', 'k8s.yaml': 'env:\n  - name: DB_PASSWORD\n    value: hunter2-old\n', 'keys.json': '{"api_keys": ["hunter2-old", "x"]}\n'}, 'before')
        self.commit({'app.yml': 'mode: dark\ndatabase:\n  host: db\n  password: hunter2-new\n', 'package.json': '{"name": "a", "dependencies": {"b": "git+https://me:hunter2-new@git.example.org/b.git"}}\n',
                     'k8s.yaml': 'env:\n  - name: DB_PASSWORD\n    value: hunter2-new\n', 'keys.json': '{"api_keys": ["hunter2-new", "x"]}\n'}, 'The password is hunter2-new now')
        told = self.viz('diff', '--commit', 'HEAD', '--out', 'out') + (self.root / 'out' / 'changes.json').read_text(encoding='utf-8') + (self.root / 'out' / 'request.json').read_text(encoding='utf-8')
        self.assertNotIn('hunter2', told)
        self.assertNotIn('\\u0000', told)
        rows = {(v['path'], v['label']): (v['before'], v['after']) for v in self.json('out/changes.json')['values']}
        self.assertEqual(rows['app.yml', 'database'], (None, f'host: db, password: {HIDDEN}'))
        self.assertEqual(rows['k8s.yaml', 'value'], (HIDDEN, HIDDEN))


if __name__ == '__main__':
    unittest.main()
