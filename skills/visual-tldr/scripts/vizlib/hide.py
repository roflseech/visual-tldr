"""Keeps passwords and keys out of everything that is written down: a page is made to be passed on.

The names of settings stay readable, so a reader still sees that a password was changed. Only the value is replaced.
"""
import hashlib
import re

HIDDEN = '(hidden)'

SECRETS = [  # what gives itself away by its form, whatever it is called
    ('a private key', re.compile(r'-----BEGIN (?:[A-Z]+ )*PRIVATE KEY')),
    ('an AWS key', re.compile(r'\b(?:AKIA|ASIA)[0-9A-Z]{16}\b')),
    ('a GitHub token', re.compile(r'\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})')),
    ('a GitLab token', re.compile(r'\bglpat-[A-Za-z0-9_-]{20,}')),
    ('a Slack token', re.compile(r'\bxox[abprs]-[A-Za-z0-9-]{20,}')),
    ('a Google key', re.compile(r'\bAIza[0-9A-Za-z_-]{35}\b')),
    ('an API key', re.compile(r'\bsk-(?:ant-|proj-|live-)?[A-Za-z0-9_-]{32,}')),
    ('a Stripe key', re.compile(r'\b[rs]k_live_[0-9A-Za-z]{20,}')),
    ('an npm token', re.compile(r'\bnpm_[A-Za-z0-9]{36}\b')),
    ('a password in an address', re.compile(r'\b[a-z][a-z0-9+]{2,12}://[^\s:/@"\'{}$<>]+:(?!pass|pwd|xxx|\*|secret|changeme|example|postgres@|root@|user|test|\$|\{|<)[^\s:/@"\'{}$<>]{8,}@(?!localhost|127\.|example)[\w.-]+')),
]
SECRET_FILES = re.compile(  # files whose whole content is nobody else's business
    r'(^|/)(\.env(\.(?!example|sample|template|dist|defaults?|test|ci)[\w.-]+)?|(?!example|sample|template)[\w-]+\.env|\.pypirc|[._]netrc|\.pgpass|\.htpasswd|\.dockercfg|id_(rsa|dsa|ecdsa|ed25519)'
    r'|[^/]+\.(pem|key|p12|pfx|jks|keystore|ppk)|(?!example|sample|template|test)[\w.-]*credentials(\.(json|ya?ml|toml|ini))?|secrets?\.(json|ya?ml|toml|ini|properties)|service-account[^/]*\.json|master\.key|\.?kube[/_-]?config(\.ya?ml)?)$')
SETTINGS = re.compile(  # files that are nothing but names and values; anywhere else a name such as "token" often means something harmless
    r'\.(ya?ml|toml|ini|cfg|conf|config|env|properties|jsonc?|json5|xml|plist|tf|tfvars|hcl|sh|bash|zsh|fish|ps1|bat|cmd|service|asset|prefab|unity|tres|tscn|godot|csproj|props|targets)$|(^|/)\.[\w-]+$|(^|/)([^/]*\.)?(Dockerfile|Containerfile|Makefile|Procfile)(\.[^/]*)?$|\.env\b[^/]*$', re.I)
TRANSLATIONS = re.compile(r'(^|/)(locales?|i18n|l10n|langs?|languages?|translations?|messages)(/|[._-])|\.(arb|po|strings)$', re.I)

WORDS = re.compile(r'[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+')
SECRET_NAME = re.compile(
    r'(?:^|_)(?:password|passwd|passwort|pwd|passphrase|passcode|secret|token|credential|authorization|jwt|dsn|connection_?string'
    r'|(?:api|app|access|secret|private|encryption|encrypt|signing|sign|auth|service|master|account|client|session|storage|shared|license|deploy|webhook)_?key)s?(?:_(?:value|base_?64|b_?64|hash|old|new|prod|live|\d+))?$')
PASSWORD = re.compile(r'(?:password|passwd|passwort|pwd|passphrase|passcode)s?(?:_\w+)?$')
HARMLESS = re.compile(  # a word of the language, a placeholder, a permission, a version, or a reference to the place where the real one stands
    r'''^(?:true|false|null|none|nil|undefined|yes|no|on|off|optional|required|string|str|number|text|password|passwort|passwd|secret|token|changeme|change[-_\ ]?(?:me|this)|todo|tbd|example|dummy|fake|test|redacted|hidden|read|write|inherit|public|bearer|basic|x{3,}|\*+|\.{3}|-+|[\[{(|>,;]+)$
    |\$\{|\{\{|\#\{|^\$\(|^\$[A-Za-z_][\w-]*\$?$|^%\w+%$|^<[^<>]+>$|^!(?:vault|ref|sub|getatt|env|env_var|reference|secret)\b
    |^[\^~<>=v\ ]*\d+(?:\.\d+)+(?:[-+(@][\w.()@/+-]*)?$
    |^(?:your|my|some|insert|replace|enter|put)[-_\ ][a-z_\ -]+$|[a-z][-_\ ]here$
    |^(?:process\.env|import\.meta|os\.(?:environ|getenv)|getenv|env|secrets|vars|config|settings|var|local|data|module)[.\[(]
    |^(?-i:[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+)$''', re.I | re.X)
READABLE = re.compile(r'[-_./: ]*[A-Za-z]+(?:[-_./: ]+(?:[A-Za-z]+|v?\d{1,4}))*[-_./: ]*')  # refresh_token, X-Auth-Token, app.state.v2
SMALL = re.compile(r'-?\d{1,5}(?:\.\d+)?')
WORTH = re.compile(r'pass|pwd|secret|token|key|credential|auth|bearer|basic|dsn|jwt|connection|://|begin|akia|asia|gh[pousr]_|github_pat|glpat|xox|aiza|sk-|k_live|npm_|\beyj', re.I)  # a line without any of these needs no closer look

QUOTED = re.compile(r'''(?<![\w.$-])(?P<q>["'`]?)(?P<name>[\w$][\w.$-]{1,80})(?P=q)(?P<sign>\]?\s*(?::\s*[A-Za-z_][\w<>\[\]|?. ]{0,40}?)?\s*(?:=>|:=|\?\?=|\|\|=|[=!]==?|=|:)\s*[bBrRfFuU]{0,2})(?P<w>["'`])(?P<value>(?:\\.|(?!(?P=w)).)+)(?P=w)''')
CALL = re.compile(r'''(?<![\w$])(?!(?:select|get|find|parse|read|expect|next|peek|match|remove|delete|load|fetch|consume|skip|try|lookup|query|on|emit)(?-i:[A-Z_]))(?P<name>\w*(?:pass|pwd|secret|token|key)\w*)(?P<sign>\(\s*)(?P<w>["'`])(?P<value>(?:\\.|(?!(?P=w)).)+)(?P=w)''', re.I)
GIVEN = re.compile(r'''(?P<ahead>\(\s*)(?P<q>["'])(?P<name>[\w$][\w.$-]{1,80})(?P=q)(?P<sign>\s*,\s*)(?P<w>["'])(?P<value>(?:\\.|(?!(?P=w)).)+)(?P=w)''')
BARE = re.compile(r'''^(?P<ahead>\s*(?:(?:export|set|ENV|ARG|-)\s+)?["']?)(?P<name>[\w.$/:@-]+)(?P<sign>["']?\s*[:=]\s*)(?P<value>[^\s"'].*?)(?P<end>["']?\s*,?\s*)$''')
FLAG = re.compile(r'(?P<ahead>(?<!\S)--?)(?P<name>[\w-]*(?:password|passwd|token|secret|api-?key))(?P<sign>[= ]+)(?P<value>[^\s"\'$-]\S*)', re.I)
TAG = re.compile(r'(?P<ahead><)(?P<name>[\w.:-]+)(?P<sign>>)(?P<value>[^<>]+)(?=</)')
PAIR = re.compile(r'''\b(?:key|name)\s*[=:]\s*(?P<q>["'])(?P<name>[^"']+)(?P=q)(?P<sign>\s*,?\s*value\s*[=:]\s*)(?P<w>["'])(?P<value>[^"']+)(?P=w)''', re.I)
NAMED = re.compile(r'''^\s*(?:-\s+)?["']?(?:name|key)["']?\s*:\s*["']?([\w.-]+)["']?\s*,?\s*$''', re.I)  # the name on one line, "value: …" on the next
VALUE_OF = re.compile(r'''^(\s*(?:-\s+)?["']?value["']?\s*:\s*)(\S.*?)(\s*,?\s*)$''', re.I)
KEY_BODY = re.compile(r'''\s*|\W*[A-Za-z0-9+/=\\]{16,}\W*|\W*[A-Za-z0-9+/]{1,15}={0,2}(?:\\n)?\W*|\W*(?:Proc-Type|DEK-Info):.*''')
NAME_AND_VALUE = re.compile(r'''\s*(?:export\s+)?["']?(?P<name>[A-Za-z_][\w.-]*)["']?\s*[:=]\s*(?P<value>.*?)\s*,?\s*$''')
SHAPE = re.compile(r'''[\s{}\[\],()]*|\s*(?:export\s+)?["']?[\w.-]+["']?\s*[:=]\s*[\[{]?\s*''')  # lines that only hold a file together
FORMS = [  # (what to look for, what stays of it)
    (re.compile(r'(\b[a-z][a-z0-9+]{2,12}://[^\s:/@"\'{}$<>]*:)(?!\$|\{|<|\*|(?i:pass(?:word)?|pwd|secret)@)[^\s/@"\'{}$<>#?]+(@)'), rf'\1{HIDDEN}\2'),
    (re.compile(r'\b((?:Bearer|Basic|token)\s+)(?=[A-Za-z_-]*\d)[A-Za-z0-9._~+/-]{16,}=*', re.I), rf'\1{HIDDEN}'),
    (re.compile(r'\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}(?:\.[A-Za-z0-9_-]*)?'), HIDDEN),
    *((pattern, HIDDEN) for what, pattern in SECRETS if what not in ('a private key', 'a password in an address')),
]


def in_words(name):
    return '_'.join(WORDS.findall(re.split(r'[/:]', str(name))[-1])).lower()


def secret_name(name):
    """Whether a setting of this name holds a secret: apiKey, DB_PASSWORD, //registry.npmjs.org/:_authToken. Not: tokenizer, passwordField, key."""
    return bool(SECRET_NAME.search(in_words(name)) or re.search(r'(?:^|[/:])_auth$', str(name)))


def is_secret(name, value, path=''):
    """Whether this value of a setting, or of a name in the code, must not be shown."""
    text = re.sub(r'\s+#.*$', '', value).strip() if isinstance(value, str) else ''
    if not text or text == HIDDEN or HARMLESS.search(text):
        return False
    if SECRET_FILES.search(path):
        return secret_name(name) or not SMALL.fullmatch(text)
    if not secret_name(name) or SMALL.fullmatch(text) or TRANSLATIONS.search(path):  # "max_tokens: 4096" is no secret
        return False
    if SETTINGS.search(path):
        return True
    if ' ' in text:  # a sentence
        return False
    if PASSWORD.search(in_words(name)):
        return len(text) > 3 and not (READABLE.fullmatch(text) and re.search(r'[-_./:]', text))
    return len(text) > 7 and not READABLE.fullmatch(text)


def hide_value(name, value, path='', found=None):
    """A value the way it may be shown. `found` collects what was hidden, for `hide_all`."""
    if isinstance(value, list):
        return [hide_value(name, x, path, found) for x in value]
    if not is_secret(name, value, path):
        return hide_text(value) if isinstance(value, str) else value
    if found is not None:
        found.add(value)
    return HIDDEN


def mark_secrets(data, path, found, name=''):
    """What a file of settings says, with a mark in place of each secret. The marks of two secrets differ, so a comparison still sees that one was changed; `hide_all` leaves of them what may be shown."""
    if isinstance(data, dict):
        own = data.get('name') or data.get('key')  # {"name": "DB_PASSWORD", "value": "…"}
        return {k: mark_secrets(x, path, found, own if str(k).lower() == 'value' and isinstance(own, str) else k) for k, x in data.items()}
    if isinstance(data, list):
        return [mark_secrets(x, path, found, name) for x in data]
    shown = hide_value(name, data, path, found)
    return data if shown == data else f'{shown}\0{hashlib.sha256(str(data).encode()).hexdigest()[:12]}'


def hide_all(data, found=(), leave=('path', 'was', 'root', 'at', 'from', 'hash', 'image')):
    """Everything that is about to be written down, without what looks like a secret, and without the values that were `found` to be one somewhere else in it."""
    known = sorted((x for x in found if len(x) > (11 if x.isalpha() else 5)), key=lambda x: (-len(x), x))  # a short word can stand anywhere
    again = re.compile(r'(?<![\w-])(?:' + '|'.join(map(re.escape, known)) + r')(?![\w-])') if known else None

    def clean(x):
        if isinstance(x, str):
            if x.startswith('data:'):
                return x
            x = re.sub('\0[0-9a-f]{0,12}', '', x) if '\0' in x else x
            return hide_text(again.sub(HIDDEN, x) if again else x)
        if isinstance(x, (list, tuple)):
            return [clean(y) for y in x]
        return {k: y if k in leave else clean(y) for k, y in x.items()} if isinstance(x, dict) else x
    return clean(data)


def names_and_values(text):
    """{name: value} of a file that holds secrets, to tell which of them are different."""
    return {m.group('name'): m.group('value') for line in text.split('\n') for m in [NAME_AND_VALUE.match(line)] if m}


def hide_text(text):
    """Any text without what gives itself away by its form."""
    if WORTH.search(text):
        for pattern, stays in FORMS:
            text = pattern.sub(stays, text)
    return text


def hide_lines(path, lines, found=None):
    """Some lines of a file, as many as before, without the secrets in them. `found` collects what was hidden, for `hide_all`."""
    whole, settings, out, inside, before = SECRET_FILES.search(path), SETTINGS.search(path), [], False, None

    def put(m):
        if not is_secret(m.group('name'), m.group('value'), path):
            return m.group()
        if found is not None:
            found.add(m.group('value'))
        a, b = m.start('value') - m.start(), m.end('value') - m.start()
        return m.group()[:a] + HIDDEN + m.group()[b:]

    for line in lines:
        inside = inside and bool(KEY_BODY.fullmatch(line))
        if inside:
            line = HIDDEN if line.strip() else line
        elif '-----BEGIN' in line and 'PRIVATE KEY' in line:
            inside = '-----END' not in line
            line = re.sub(r'(-----BEGIN [A-Z ]*-----).*?[A-Za-z0-9+/=]{16,}.*', rf'\1{HIDDEN}', line)
        elif whole:
            if line.strip() and not re.match(r'\s*[#;\[]', line) and not SHAPE.fullmatch(line):
                shown = BARE.sub(put, line) if BARE.match(line) else QUOTED.sub(put, line) if QUOTED.search(line) else HIDDEN
                line = hide_text(shown)
        elif before or WORTH.search(line):
            named, told = NAMED.match(line), VALUE_OF.match(line) if before else None
            if told and is_secret(before, told.group(2).strip('"\''), path):
                line = told.group(1) + hide_value(before, told.group(2).strip('"\''), path, found) + told.group(3)
            else:
                line = CALL.sub(put, GIVEN.sub(put, QUOTED.sub(put, line)))
                if settings:
                    line = TAG.sub(put, PAIR.sub(put, FLAG.sub(put, BARE.sub(put, line))))
                line = hide_text(line)
            before = named.group(1) if settings and named and secret_name(named.group(1)) else None
        out.append(line)
    return out
