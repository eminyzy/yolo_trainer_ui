"""Secili kaynak dosyalari birden fazla yerel Git reposuna kopyalayip GitHub'a gonderir.

Komut satirindan:  python git_sync.py --dry-run
"""
import argparse
import datetime as dt
import filecmp
import json
import os
import re
import shutil
import signal
import subprocess
from pathlib import Path
from typing import Callable, NamedTuple

CONFIG_NAME = "sync_targets.json"
ALLOWED_EXTS = {".py", ".md", ".txt"}
BLOCKED_DIRS = {".git", "runs", "test_ciktilari", "hard_negatives"}
TIMEOUT = 120  # saniye, her git komutu icin

Log = Callable[[str], None]


class SyncResult(NamedTuple):
    name: str
    ok: bool
    detail: str


class SyncError(Exception):
    pass


def _mask(text: str) -> str:
    """URL icindeki kullanici/token bilgisini loga yazma."""
    return re.sub(r"(https?://)[^/@\s]+@", r"\1***@", text)


def _kill_tree(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    else:
        os.killpg(proc.pid, signal.SIGKILL)


def _git(repo: Path, log: Log, *args: str, check: bool = True, quiet: bool = False):
    """git calistirir; (donus_kodu, cikti) verir. Sifre sormaz, beklemede kalmaz."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    if not quiet:
        log(f"  $ git {' '.join(args)}")
    try:
        proc = subprocess.Popen(
            ["git", "-c", "core.quotepath=false", "-C", str(repo), *args],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            start_new_session=os.name != "nt",
        )
    except FileNotFoundError:
        raise SyncError("git bulunamadı. Git kurulu ve PATH'te olmalı.")
    try:
        out, _ = proc.communicate(timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        proc.communicate()
        raise SyncError(f"git {args[0]} zaman aşımına uğradı ({TIMEOUT} sn).")
    out = _mask(out.rstrip())
    if out and not quiet:
        log("    " + out.replace("\n", "\n    "))
    if check and proc.returncode != 0:
        last = out.splitlines()[-1] if out else f"kod {proc.returncode}"
        raise SyncError(f"git {args[0]} başarısız: {last}")
    return proc.returncode, out


def _normalize_url(url: str) -> str:
    """https, ssh ve git@ bicimlerini karsilastirilabilir hale getirir."""
    url = url.strip().replace("\\", "/").rstrip("/")
    url = re.sub(r"^git@([^:]+):", r"\1/", url)
    url = re.sub(r"^(https?|ssh)://([^/@]+@)?", "", url)
    return re.sub(r"\.git$", "", url).lower()


def load_config(path: str) -> dict:
    try:
        with open(path, encoding="utf-8-sig") as f:
            cfg = json.load(f)
    except FileNotFoundError:
        raise SyncError(f"Ayar dosyası bulunamadı: {path}")
    except (OSError, ValueError) as exc:
        raise SyncError(f"Ayar dosyası okunamadı: {exc}")
    if not isinstance(cfg, dict) or not cfg.get("source_files") or not cfg.get("targets"):
        raise SyncError("Ayar dosyasında 'source_files' ve 'targets' dolu olmalı.")
    return cfg


def _check_sources(base: Path, names: list) -> list:
    """Sadece ayar dosyasinin klasorundeki izinli kod dosyalarini kabul eder."""
    files = []
    for name in names:
        path = (base / str(name)).resolve()
        if base not in path.parents:
            raise SyncError(f"Kaynak dosya proje klasörü dışında: {name}")
        rel = path.relative_to(base)
        if path.suffix.lower() not in ALLOWED_EXTS or BLOCKED_DIRS & {p.lower() for p in rel.parts}:
            raise SyncError(f"Bu dosyanın gönderilmesine izin yok: {name}")
        if not path.is_file():
            raise SyncError(f"Kaynak dosya yok: {name}")
        files.append((path, rel.as_posix()))
    return files


def _sync_one(target: dict, files: list, note: str, dry_run: bool, log: Log) -> str:
    repo_text = os.path.expandvars(os.path.expanduser(str(target.get("repo_dir") or "")))
    if not repo_text:
        raise SyncError("'repo_dir' boş.")
    repo = Path(repo_text).resolve()
    branch = str(target.get("branch") or "main")
    expected = str(target.get("remote_url") or "")
    if not (repo / ".git").exists():
        raise SyncError(f".git bulunamadı: {repo}")

    # Yanlis repoya kod gitmesin: push adresi beklenenle ayni degilse bu repo atlanir
    _, urls = _git(repo, log, "remote", "get-url", "--push", "--all", "origin", quiet=True)
    log(f"  origin: {urls}")
    if not expected or any(_normalize_url(u) != _normalize_url(expected) for u in urls.splitlines()):
        raise SyncError(f"UYARI: origin adresi beklenen repoyla eşleşmiyor ({expected or 'remote_url boş'}).")

    code, current = _git(repo, log, "symbolic-ref", "--short", "HEAD", check=False, quiet=True)
    if code != 0 or current != branch:
        raise SyncError(f"Repo '{branch}' dalında değil (şu an: {current if code == 0 else 'kopuk HEAD'}).")

    dest_rel = str(target.get("dest_rel_dir") or "")
    dest_dir = (repo / dest_rel).resolve()
    if dest_dir != repo and repo not in dest_dir.parents:
        raise SyncError(f"'dest_rel_dir' repo dışına çıkıyor: {dest_rel}")
    if ".git" in (p.lower() for p in dest_dir.relative_to(repo).parts):
        raise SyncError("'dest_rel_dir' .git içinde olamaz.")
    pairs = [(src, dest_dir / rel) for src, rel in files]
    rels = [dst.relative_to(repo).as_posix() for _, dst in pairs]

    # Kopyalamanin uzerine yazacagi, commit edilmemis elle degisiklik var mi?
    for (src, dst), rel in zip(pairs, rels):
        _, status = _git(repo, log, "status", "--porcelain", "--", rel, quiet=True)
        if status and dst.is_file() and not filecmp.cmp(src, dst, shallow=False):
            raise SyncError(f"Repoda commit edilmemiş farklı bir kopya var: {rel}")

    _, heads = _git(repo, log, "ls-remote", "--heads", "origin", f"refs/heads/{branch}")
    remote_has_branch = f"refs/heads/{branch}" in heads
    if remote_has_branch and not dry_run:
        _git(repo, log, "fetch", "origin", branch)
        if target.get("pull_ff_only", True):
            _git(repo, log, "pull", "--ff-only", "origin", branch)

    # Daha once push edilememis commit'ler; baska dosya iceriyorsa dokunma
    has_head = _git(repo, log, "rev-parse", "--verify", "-q", "HEAD", check=False, quiet=True)[0] == 0
    pending = 0
    if has_head:
        span = f"origin/{branch}..HEAD" if remote_has_branch else "HEAD"
        _, count = _git(repo, log, "rev-list", "--count", span, quiet=True)
        pending = int(count)
        if pending:
            _, names = _git(repo, log, "log", "-m", "--format=", "--name-only", span, quiet=True)
            foreign = sorted(set(filter(None, names.splitlines())) - set(rels))
            if foreign:
                raise SyncError(
                    "Push edilmemiş başka commit'ler var, elle kontrol et: " + ", ".join(foreign[:5])
                )

    changed = [r for (s, d), r in zip(pairs, rels)
               if not d.is_file() or not filecmp.cmp(s, d, shallow=False)]

    if dry_run:
        if changed:
            return "DENEME: gönderilecek dosyalar: " + ", ".join(changed)
        if pending:
            return f"DENEME: bekleyen {pending} commit push edilecek."
        return "DENEME: yerel kopya güncel, gönderilecek yeni şey yok."

    for rel in rels:
        # izlenmeyen ve .gitignore'a takilan dosya sessizce atlanmasin
        if _git(repo, log, "check-ignore", "-q", "--", rel, check=False, quiet=True)[0] == 0:
            raise SyncError(f"Dosya .gitignore tarafından yok sayılıyor: {rel}")
    for src, dst in pairs:
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not (dst.exists() and os.path.samefile(src, dst)):
            shutil.copyfile(src, dst)

    _, status = _git(repo, log, "status", "--porcelain", "--", *rels)
    if status:
        message = note.strip() or f"Arayüz güncellemesi {dt.datetime.now():%Y-%m-%d %H:%M}"
        _git(repo, log, "add", "--", *rels)
        _git(repo, log, "commit", "-m", message, "--", *rels)
    elif not pending and remote_has_branch:
        return "Değişiklik yok, atlandı."

    _git(repo, log, "push", "origin", branch)
    return "Gönderildi."


def sync_to_repos(
    config_path: str, note: str = "", dry_run: bool = False, log: Log = print
) -> list:
    """Her hedefi ayri ayri dener; birinin hatasi digerini engellemez."""
    config = Path(config_path).resolve()
    cfg = load_config(str(config))
    files = _check_sources(config.parent, cfg["source_files"])
    results = []
    for number, target in enumerate(cfg["targets"], 1):
        name = str(target.get("name") or f"hedef {number}")
        log(f"\n── {name} ──")
        try:
            results.append(SyncResult(name, True, _sync_one(target, files, note, dry_run, log)))
        except (SyncError, OSError, ValueError) as exc:
            results.append(SyncResult(name, False, _mask(str(exc))))

    log("\n── Özet ──")
    for r in results:
        log(f"  {'✔' if r.ok else '✖'} {r.name}: {r.detail}")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Kaynak dosyaları GitHub repolarına gönderir.")
    parser.add_argument("--config", default=str(Path(__file__).with_name(CONFIG_NAME)))
    parser.add_argument("--note", default="", help="Kısa commit notu")
    parser.add_argument("--dry-run", action="store_true", help="Hiçbir şeyi değiştirmeden kontrol et")
    opts = parser.parse_args()
    try:
        done = sync_to_repos(opts.config, opts.note, opts.dry_run)
    except SyncError as exc:
        raise SystemExit(f"✖ {exc}")
    raise SystemExit(0 if all(r.ok for r in done) else 1)
