// Colours for code: comments, strings and key words of the languages that a project may hold. The pattern of a language is made when it is first needed.

const KEY_WORDS = { // after the | those that are key words only in front of another word: `type Row = …`, but not `type: 'x'`
  js: 'any async await bigint boolean break case catch class const continue debugger default delete do else enum export extends false finally for function if implements import in instanceof interface let never new null number private protected public readonly return static string super switch symbol this throw true try typeof undefined unknown var void while with yield|abstract as asserts declare from get infer is keyof namespace of override satisfies set type using',
  cs: 'abstract as async await base bool break byte case catch char checked class const continue decimal default delegate do double else enum event explicit extern false finally fixed float for foreach goto if implicit in init int interface internal is lock long nameof namespace new null object operator out override params private protected public readonly ref return sbyte sealed short sizeof stackalloc static string struct switch this throw true try typeof uint ulong unchecked unsafe ushort using var virtual void volatile when where while yield|get partial record required set',
  java: 'abstract assert boolean break byte case catch char class const continue default do double else enum extends false final finally float for goto if implements import instanceof int interface long native new null package private protected public return short static super switch synchronized this throw throws transient true try var void volatile while|def permits record sealed yield',
  kt: 'abstract as break by catch class companion const continue data do else enum false final finally for fun if import in infix inline interface internal is lateinit null object open operator override package private protected public return sealed super suspend this throw true try typealias val var vararg when while|actual annotation constructor expect external get init inner out reified set tailrec where',
  scala: 'abstract case catch class def do else enum extends false final finally for given if implicit import lazy match new null object override package private protected return sealed super then this throw trait true try val var while with yield|end export extension inline opaque open type using',
  go: 'any bool break byte case chan const continue default defer else error fallthrough false float32 float64 for func go goto if import int int8 int16 int32 int64 interface iota map nil package range return rune select string struct switch true type uint uint8 uint16 uint32 uint64 uintptr var',
  rs: 'as async await bool break char const continue crate dyn else enum extern f32 f64 false fn for i8 i16 i32 i64 i128 if impl in isize let loop macro_rules match mod move mut pub ref return self Self static str struct super trait true type u8 u16 u32 u64 u128 unsafe use usize where while',
  c: 'alignas alignof auto bool break case catch char class concept const consteval constexpr const_cast continue co_await co_return co_yield decltype default delete do double dynamic_cast else enum explicit extern false final float for friend goto half if inline int long mutable namespace new noexcept nullptr NULL operator override private protected public register reinterpret_cast requires restrict return short signed sizeof static static_assert static_cast struct switch template this thread_local throw true try typedef typename union unsigned using virtual void volatile while',
  swift: 'Any as associatedtype async await break case catch class continue convenience default defer deinit do else enum extension fallthrough false fileprivate final for func guard if import in init inout internal is lazy let mutating nil open override private protocol public repeat required rethrows return self Self some static struct subscript super switch throw throws true try typealias unowned var weak where while|actor didSet dynamic get indirect operator set willSet',
  php: 'abstract and array as bool break callable case catch class clone const continue declare default do echo else elseif empty endfor endforeach endif endswitch endwhile enum extends false final finally float fn for foreach function global goto if implements include include_once instanceof insteadof int interface isset iterable match mixed namespace never new null or print private protected public readonly require require_once return self static string switch throw trait true try unset use var void while xor yield',
  dart: 'abstract as assert async await bool break case catch class const continue covariant default do double dynamic else enum extends extension external factory false final finally for if implements import in int interface is late library mixin new null num operator part required rethrow return sealed static super switch this throw true try typedef var void while with yield|base export get on set show hide',
  py: 'and as assert async await break class continue def del elif else except False finally for from global if import in is lambda None nonlocal not or pass raise return self True try while with yield|case match type',
  rb: 'alias and attr_accessor attr_reader attr_writer begin break case class def do else elsif end ensure extend false for if in include module next nil not or prepend private protected public raise redo require require_relative rescue retry return self super then true undef unless until when while yield',
  lua: 'and break do else elseif end false for function goto if in local nil not or repeat return self then true until while',
  ex: 'after alias and case catch cond def defdelegate defexception defguard defimpl defmacro defmacrop defmodule defoverridable defp defprotocol defstruct do else end false fn for if import in nil not or quote raise receive require rescue super true try unless unquote use when with',
  gd: 'and as assert await bool break class class_name const continue elif else enum extends false float for func if in int is match not null or pass preload return self signal static super true var void when while|setget tool',
  sh: 'case do done elif else esac exit export fi for function if in local readonly return shift source then trap unset until while',
  sql: 'add all alter and as asc begin between by case check column commit constraint create cross default delete desc distinct drop else end exists false foreign from full function group having if in index inner insert into is join key left like limit not null on or order outer primary references replace returning right rollback select set table then transaction trigger true union unique update using values view when where with',
  data: 'true false null yes no on off',
};
const SLASHES = '\\/\\/[^\\n]*|\\/\\*[\\s\\S]*?(?:\\*\\/|$)', HASHES = '#[^\\n]*', DOUBLE = '"(?:\\\\.|[^"\\\\\\n])*"', SINGLE = "'(?:\\\\.|[^'\\\\\\n])*'", THREE = '"""[\\s\\S]*?"""', BOTH = `${DOUBLE}|${SINGLE}`;
const TONGUES = [ // file endings, what a comment looks like, what a string looks like, key words
  ['ts tsx mts cts js jsx mjs cjs vue svelte astro', SLASHES, `${BOTH}|\`(?:\\\\.|[^\`\\\\])*\`|\\/(?<=(?:^|[=(,:;!&|?{}\\[]|=>|\\breturn)\\s*\\/)(?![*\\/ ])(?:\\\\.|\\[(?:\\\\.|[^\\]\\\\\\n])*\\]|[^\\/\\\\\\n\\[])+\\/[a-z]*`, 'js'],
  ['cs csx', SLASHES, `\\$*${THREE}|(?:\\$@|@\\$|@)"(?:[^"]|"")*"|\\$?${DOUBLE}|${SINGLE}`, 'cs'],
  ['java groovy gradle', SLASHES, `${THREE}|${BOTH}`, 'java'], ['kt kts', SLASHES, `${THREE}|${BOTH}`, 'kt'], ['scala sc sbt', SLASHES, `${THREE}|${BOTH}`, 'scala'], ['swift', SLASHES, `${THREE}|${DOUBLE}`, 'swift'],
  ['dart', SLASHES, `${THREE}|'''[\\s\\S]*?'''|${BOTH}`, 'dart'], ['go', SLASHES, `\`[^\`]*\`|${BOTH}`, 'go'], ['rs', SLASHES, `\\br(#*)"[\\s\\S]*?"\\1|b?"(?:\\\\.|[^"\\\\])*"|b?'(?:\\\\[^']*|[^'\\\\])'`, 'rs'],
  ['c h cc cpp cxx hpp hh hxx ino m mm shader hlsl glsl cginc compute gdshader wgsl metal proto', SLASHES, BOTH, 'c'], ['php', `${SLASHES}|#(?!\\[)[^\\n]*`, BOTH, 'php'],
  ['py pyi pyx', HASHES, `\\b[rbuf]{0,2}(?:${THREE}|'''[\\s\\S]*?''')|(?:${THREE}|'''[\\s\\S]*?''')|${BOTH}`, 'py'], ['rb rake gemspec', HASHES, BOTH, 'rb'], ['ex exs heex', HASHES, `${THREE}|${DOUBLE}`, 'ex'], ['gd', HASHES, `${THREE}|${BOTH}`, 'gd'],
  ['lua', '--\\[(?<n>=*)\\[[\\s\\S]*?\\]\\k<n>\\]|--[^\\n]*', `\\[\\[[\\s\\S]*?\\]\\]|${BOTH}`, 'lua'], ['sh bash zsh', '(?<![\\w$\\\\{])#[^\\n]*', `"(?:\\\\.|[^"\\\\])*"|'[^']*'`, 'sh'],
  ['sql', '--[^\\n]*|\\/\\*[\\s\\S]*?\\*\\/', "'(?:''|[^'])*'", 'sql'], ['json jsonc json5 tf hcl', `${SLASHES}|(?<=^\\s*)#[^\\n]*`, DOUBLE, 'data'],
  ['yml yaml toml ini cfg conf env properties dockerfile makefile tres tscn godot', '(?<=^|\\s)[#;][^\\n]*', BOTH, 'data'],
  ['html htm xml xaml svg uxml cshtml razor csproj props targets', '<!--[\\s\\S]*?-->', DOUBLE, ''], ['css scss less uss', '\\/\\*[\\s\\S]*?\\*\\/|(?<![:\\w])\\/\\/[^\\n]*', BOTH, ''],
];
const LEXERS = new Map();
const lexer = path => {
  const name = path.split('/').pop().toLowerCase(), end = name.split('.').pop();
  if (LEXERS.has(end)) return LEXERS.get(end);
  const found = TONGUES.find(([ends]) => ends.split(' ').includes(end)); let pattern = null;
  if (found) {
    const [, notes, strings, key] = found, [hard, soft] = (KEY_WORDS[key] ?? '').split('|'), any = list => list.split(' ').join('|');
    pattern = new RegExp(`(?<c>${notes})|(?<s>${strings.replace('(#*)', '(?<q>#*)').replace('\\1', '\\k<q>')})` + (hard ? `|(?<![\\w$.@-])(?:${any(hard)})(?![\\w$-])` + (soft ? `|(?<![\\w$.])(?:${any(soft)})(?=[ \\t]+[\\w$\\[{'"*(])` : '') : ''), key === 'sql' ? 'gim' : 'gm');
  }
  LEXERS.set(end, pattern);
  return pattern;
};
const esc = t => t.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const lit = (path, text) => { // one piece of HTML per line
  const pattern = lexer(path);
  if (!pattern) return esc(text).split('\n');
  let out = '', last = 0;
  const mark = (c, t) => t.split('\n').map(l => l && `<i class="${c}">${esc(l)}</i>`).join('\n');
  for (const m of text.matchAll(pattern)) { if (!m[0]) continue; out += esc(text.slice(last, m.index)) + mark(m.groups.c !== undefined ? 'c' : m.groups.s !== undefined ? 's' : 'k', m[0]); last = m.index + m[0].length; }
  return (out + esc(text.slice(last))).split('\n');
};
