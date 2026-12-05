"""wb workbench: find / show / done. Output is kept short and never cut silently."""
import argparse, inspect, os, re, subprocess, sys

MAX_OUT = 3800
SKIP_DIRS = {'.git', '__pycache__', 'build', 'dist', '.tox', '.venv', 'venv', 'node_modules', '.mypy_cache', '.pytest_cache'}


def workspace():
    for fr in inspect.stack():
        cwd = fr.frame.f_locals.get('_orig_cwd')
        if isinstance(cwd, str) and os.path.isdir(cwd):
            return cwd
    for cand in (os.getcwd(), os.environ.get('SWE_WORKSPACE'), '/workspace', os.environ.get('PWD')):
        if cand and os.path.isdir(os.path.join(cand, '.git')):
            return cand
    return '/workspace'


WS = workspace()
_out = []


def emit(s=''):
    _out.append(s)


def flush():
    text = '\n'.join(_out)
    if len(text) > MAX_OUT:
        text = text[:MAX_OUT] + '\n[wb: output shortened at %d chars; narrow your query]' % MAX_OUT
    print(text)


def sh(cmd, timeout=40):
    r = subprocess.run(cmd, shell=True, cwd=WS, capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def is_test_path(p):
    parts = p.lower().split('/')
    name = parts[-1]
    return (any(x in ('tests', 'test', 'testing') for x in parts[:-1])
            or name.startswith('test_') or name.endswith('_test.py') or name == 'conftest.py')


def py_files():
    for root, dirs, files in os.walk(WS):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith('.')]
        for f in files:
            if f.endswith('.py') and not f.startswith('.adk_exec_'):
                full = os.path.join(root, f)
                yield os.path.relpath(full, WS)


def cmd_find(q):
    import math
    sep = r'[|\n]' if '|' in q else r'[,\n]'
    terms = [t.strip() for t in re.split(sep, q) if t.strip()]
    if not terms:
        emit('wb find: give identifiers separated by |'); return
    scores = []
    for rel in py_files():
        try:
            lines = open(os.path.join(WS, rel), errors='replace').read().splitlines()
        except OSError:
            continue
        hits = {}
        for i, line in enumerate(lines, 1):
            for t in terms:
                if t in line:
                    hits.setdefault(t, []).append(i)
        if not hits:
            continue
        distinct = len(hits)
        defs = sum(1 for t in hits for i in hits[t]
                   if re.match(r'\s*(def|class|async def)\s+' + re.escape(t) + r'\b', lines[i - 1]))
        # how heavily the file USES each term (log scale), not just whether it appears
        density = sum(math.log2(1 + len(v)) for v in hits.values())
        score = distinct * 10 + defs * 5 + density * 2
        if is_test_path(rel):
            score *= 0.4
        scores.append((score, rel, hits, lines))
    if not scores:
        emit('wb find: no file contains any of: %s. Try other identifiers from the issue.' % ', '.join(terms)); return
    scores.sort(key=lambda x: -x[0])
    emit('wb find: %d files matched; top %d (uses per term in parentheses):' % (len(scores), min(8, len(scores))))
    for score, rel, hits, lines in scores[:8]:
        tag = ' [test file]' if is_test_path(rel) else ''
        counts = ', '.join('%s x%d' % (t, len(hits[t])) for t in terms if t in hits)
        emit('%s  (%s)%s' % (rel, counts, tag))
        # prefer lines that contain several terms together (where they interact)
        multi = sorted({i for t in hits for i in hits[t]
                        if sum(1 for u in terms if u in lines[i - 1]) >= 2})
        seen = multi[:3]
        if len(seen) < 3:
            for t in hits:
                for i in hits[t][:2]:
                    if i not in seen and len(seen) < 3:
                        seen.append(i)
        for i in sorted(seen):
            emit('    %d: %s' % (i, lines[i - 1].strip()[:140]))
    named = [rel for _, rel, _, _ in scores if os.path.splitext(os.path.basename(rel))[0].lower() in [t.lower() for t in terms]]
    if named:
        emit('Note: %s is named after a search term. It DEFINES that thing; a bug is often where it is USED. '
             'Check the top-ranked files above that use it most before settling on the file with the matching name.' % ', '.join(named[:3]))
    emit('Next: wb show "<file>:<start>-<end>" around the best line.')


def cmd_show(spec):
    m = re.match(r'(.+?):(\d+)-(\d+)$', spec.strip())
    if not m:
        emit('wb show: use "path/to/file.py:START-END"'); return
    rel, a, b = m.group(1), int(m.group(2)), int(m.group(3))
    path = rel if os.path.isabs(rel) else os.path.join(WS, rel)
    if not os.path.isfile(path):
        emit('wb show: no such file %s' % rel); return
    lines = open(path, errors='replace').read().splitlines()
    a = max(1, a); b = min(len(lines), b, a + 119)
    emit('%s lines %d-%d of %d' % (rel, a, b, len(lines)))
    for i in range(a, b + 1):
        emit('%5d  %s' % (i, lines[i - 1][:200]))
    if b < len(lines) and b == a + 119:
        emit('[wb: 120-line limit; show the next range if needed]')


SCRATCH = re.compile(r'^(repro|reproduce|scratch|debug|tmp|temp|test_repro|check|verify)[\w-]*\.(py|txt|log)$', re.I)
PROTECTED = re.compile(r'(^|/)(conftest\.py|pytest\.ini|pyproject\.toml|tox\.ini|setup\.cfg|\.pytest\.ini)$')


def cmd_done():
    problems, notes = [], []
    sh('git add -N . 2>/dev/null')
    base = '_swegemma_baseline'
    rc, _, _ = sh('git rev-parse -q --verify %s' % base)
    if rc != 0:
        base = 'HEAD'
    # remove obvious scratch files the agent created at the repo root
    rc, added_files, _ = sh('git diff --name-only --diff-filter=A %s' % base)
    for f in added_files.split():
        if '/' not in f and SCRATCH.match(f):
            try:
                os.remove(os.path.join(WS, f))
                sh('git rm -q --cached -- %s 2>/dev/null; git reset -q -- %s 2>/dev/null' % (f, f))
                notes.append('removed scratch file %s (scratch files belong in /tmp)' % f)
            except OSError:
                pass
    sh('git add -N . 2>/dev/null')
    rc, names, _ = sh('git diff --name-only %s' % base)
    changed = [n for n in names.split() if n]
    if not changed:
        problems.append('EMPTY PATCH: no file differs from the original. Make your edit first.')
    graded = [c for c in changed if not is_test_path(c) and not PROTECTED.search(c)]
    ignored = [c for c in changed if c not in graded]
    if changed and not graded:
        problems.append('Only test/config files changed; those are NOT graded. Edit the source implementation.')
    if ignored:
        notes.append('not graded (stripped): %s' % ', '.join(ignored))
    rc, stat, _ = sh('git diff --stat %s' % base)
    emit('wb done: diff vs %s' % base)
    for line in stat.splitlines()[-12:]:
        emit('  ' + line)
    rc, diff, _ = sh('git diff -U0 %s -- %s' % (base, ' '.join(graded)) if graded else 'true')
    added = [l[1:] for l in diff.splitlines() if l.startswith('+') and not l.startswith('+++')]
    dbg = [l.strip() for l in added if re.search(r'\bprint\(|breakpoint\(|pdb\.set_trace|DEBUG', l)]
    if dbg:
        problems.append('possible debug lines added (remove unless the issue asks for output): ' + ' | '.join(d[:80] for d in dbg[:4]))
    # same code still elsewhere? (partial fixes: changed one occurrence, missed its twin)
    removed = []
    for l in diff.splitlines():
        if l.startswith('-') and not l.startswith('---'):
            t = l[1:].strip()
            if len(t) >= 20 and not t.startswith(('#', '"""', "'''")) and t not in removed:
                removed.append(t)
    twins = []
    if removed:
        for rel in py_files():
            if is_test_path(rel):
                continue
            try:
                lines = open(os.path.join(WS, rel), errors='replace').read().splitlines()
            except OSError:
                continue
            for i, line in enumerate(lines, 1):
                if line.strip() in removed:
                    twins.append('%s:%d  %s' % (rel, i, line.strip()[:90]))
    if twins:
        problems.append('code you changed still exists unchanged elsewhere; check whether it needs the same fix: ' + ' || '.join(twins[:4]))
    env = dict(os.environ)
    env['PYTHONPATH'] = os.pathsep.join([os.path.join(WS, 'src'), WS, env.get('PYTHONPATH', '')])
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    for f in graded:
        if not f.endswith('.py') or not os.path.exists(os.path.join(WS, f)):
            continue
        try:
            compile(open(os.path.join(WS, f), encoding='utf-8', errors='replace').read(), f, 'exec')
        except SyntaxError as e:
            problems.append('SYNTAX ERROR in %s line %s: %s' % (f, e.lineno, e.msg))
            continue
        mod = f[:-3].replace('/', '.')
        if mod.startswith('src.'):
            mod = mod[4:]
        if mod.endswith('.__init__'):
            mod = mod[:-9]
        if mod.startswith(('docs_src.', 'docs.', 'examples.', 'scripts.')):
            continue
        r = subprocess.run([sys.executable, '-B', '-c', 'import importlib,sys; importlib.import_module(sys.argv[1])', mod],
                           cwd=WS, capture_output=True, text=True, env=env, timeout=40)
        if r.returncode != 0:
            last = (r.stderr.strip().splitlines() or [''])[-1]
            problems.append('IMPORT FAILS for %s: %s' % (mod, last[:160]))
    for n in notes:
        emit('note: ' + n)
    if problems:
        emit('FIX FIRST:')
        for p in problems:
            emit('  - ' + p)
    else:
        emit('READY: patch is non-empty, compiles and imports. Re-read the issue once, then call submit_patch.')


def install_copy():
    # copy this script into the repo's .git dir (never part of the diff) so later calls
    # can run through run_command: python3 .git/wb.py --find "..."
    try:
        src = os.path.abspath(__file__)
    except NameError:
        return
    gd = os.path.join(WS, '.git')
    if not os.path.isdir(gd) or os.path.abspath(src) == os.path.join(gd, 'wb.py'):
        return
    try:
        code = open(src).read()
        for dst in (os.path.join(gd, 'wb.py'), '/tmp/wb.py'):
            try:
                with open(dst, 'w') as f:
                    f.write(code)
            except OSError:
                pass
        emit('[wb installed: from now on use run_command: python3 .git/wb.py --find "a|b"  /  --show "file.py:1-80"  /  --done 1]')
    except OSError:
        pass


def main():
    install_copy()
    ap = argparse.ArgumentParser()
    ap.add_argument('--find'); ap.add_argument('--show'); ap.add_argument('--done')
    a, _ = ap.parse_known_args()
    try:
        if a.find is not None:
            cmd_find(a.find)
        elif a.show is not None:
            cmd_show(a.show)
        elif a.done is not None:
            cmd_done()
        else:
            emit('wb: pass exactly one of find / show / done')
    except Exception as e:  # never crash the agent's turn
        emit('wb error: %s: %s' % (type(e).__name__, e))
    flush()


main()
