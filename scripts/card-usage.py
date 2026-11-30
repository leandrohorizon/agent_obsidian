#!/usr/bin/env python3
"""Mede tokens e tempo por card, a partir das sessoes locais do Copilot.

Fonte: `~/.copilot/session-state/<id>/events.jsonl` (eventos
`session.usage_record`, gravados pelo harness a cada chamada ao modelo) e
`workspace.yaml` (repositorio, branch e nome da sessao).

Atribuicao ao card, em ordem:

1. `branch:` do frontmatter — sessao com o mesmo `branch` e o mesmo repositorio.
   E a chave confiavel: uma branch por card `implementation`.
2. Nome do card contido no `name:` da sessao — fallback para cards sem branch
   (`report`, `investigation`, `experiment`, `epic`). Menos preciso: depende de o
   comando ter sido chamado com o nome do card.

Subcomandos:

  scan    lista as sessoes e o uso de cada uma
  card    soma o uso do card; `--write` acumula no frontmatter
  write   atalho para `card --write`

Campos gravados no frontmatter (escalares, compativeis com o parser awk de
`commands/lib/common.sh`):

  metricas_sessoes      sessoes distintas ja atribuidas ao card (uma sessao que
                        atravessa dois `write` continua valendo 1)
  metricas_tokens_in    tokens de entrada somados (inclui o que o provedor
                        reportar como cache)
  metricas_tokens_out   tokens de saida
  metricas_modelo_min   minutos de modelo (soma de `duration`, nao relogio de
                        parede — nao inclui tempo parado)
  metricas_em           timestamp do ultimo evento contabilizado; a proxima
                        execucao conta so o que veio depois, sem contar de novo

A atribuicao e por evento, nao por sessao: sessao em andamento continua
gravando, e filtrar pela ultima marca dela recontaria tudo.

O que os numeros nao dizem:

- Cache nao e separado de `tokens_in`: em provedor BYOK o campo de cache vem
  zerado.
- Custo nao e medido: em BYOK o `cost` do evento vem `0.0`, e reportar preco a
  partir dele seria inventar.

Uso:
  python scripts/card-usage.py scan [--repo owner/repo] [--limit N]
  python scripts/card-usage.py card --path CARD [--write] [--explain] [--json]

Somente leitura, exceto `--write`.
"""

import argparse
import collections
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

YAML_LINE = re.compile(r"^([a-z_]+):\s*(.*)$")
FRONTMATTER_BOUNDARY = "---"
CAMPOS = (
    "metricas_sessoes",
    "metricas_tokens_in",
    "metricas_tokens_out",
    "metricas_modelo_min",
    "metricas_em",
)


def configure_stdout():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def normalize(text):
    if not text:
        return ""
    without_accents = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(without_accents.lower().split())


def normalize_repo(url):
    """`git@github.com:o/r.git` e `https://github.com/o/r` -> `o/r`."""
    if not url:
        return ""
    text = normalize(url)
    text = text.replace("git@", "").replace("https://", "").replace("http://", "").replace("ssh://", "")
    text = text.replace(":", "/").removesuffix(".git")
    parts = [p for p in text.split("/") if p]
    return "/".join(parts[-2:]) if len(parts) >= 2 else ""


def state_root():
    return Path(os.path.expanduser("~")) / ".copilot" / "session-state"


def read_yaml(path):
    meta = {}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return meta
    for line in text.splitlines():
        match = YAML_LINE.match(line)
        if match and match.group(2):
            meta[match.group(1)] = match.group(2).strip()
    return meta


def read_usage(events_path, since=None):
    """Soma os `session.usage_record` de uma sessao, ignorando eventos <= `since`.

    O filtro e por **evento**, nao por sessao: uma sessao em andamento continua
    gravando, e filtrar pela ultima marca dela recontaria tudo na execucao
    seguinte.
    """
    totals = collections.Counter()
    if not events_path.is_file():
        return totals
    try:
        text = events_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return totals
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") != "session.usage_record":
            continue
        stamp = event.get("timestamp") or ""
        if since and stamp and stamp <= since:
            continue
        usage = (event.get("data") or {}).get("usage") or {}
        totals["calls"] += 1
        totals["in"] += int(usage.get("inputTokens") or 0)
        totals["out"] += int(usage.get("outputTokens") or 0)
        totals["cache_read"] += int(usage.get("cacheReadTokens") or 0)
        totals["duration_ms"] += int(usage.get("duration") or 0)
        if stamp:
            totals["last"] = max(totals["last"], stamp) if totals["last"] else stamp
    return totals


def load_sessions(root, since=None):
    sessions = []
    if not root.is_dir():
        return sessions
    for folder in sorted(root.iterdir()):
        if not folder.is_dir():
            continue
        workspace = folder / "workspace.yaml"
        if not workspace.is_file():
            continue
        usage = read_usage(folder / "events.jsonl", since)
        if not usage["calls"]:
            continue
        meta = read_yaml(workspace)
        sessions.append(
            {
                "id": folder.name,
                "repo": normalize_repo(meta.get("repository")),
                "branch": meta.get("branch", ""),
                "name": meta.get("name", ""),
                "cwd": meta.get("cwd", ""),
                "calls": usage["calls"],
                "tokens_in": usage["in"],
                "tokens_out": usage["out"],
                "cache_read": usage["cache_read"],
                "duration_ms": usage["duration_ms"],
                "last": usage["last"] or "",
            }
        )
    return sessions


def parse_frontmatter(text):
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != FRONTMATTER_BOUNDARY:
        return {}, 0, 0
    for index in range(1, len(lines)):
        if lines[index].strip() == FRONTMATTER_BOUNDARY:
            fields = {}
            for line in lines[1:index]:
                match = YAML_LINE.match(line.rstrip("\n"))
                if match:
                    fields[match.group(1)] = match.group(2).strip()
            return fields, 1, index
    return {}, 0, 0


def set_frontmatter(text, updates):
    lines = text.splitlines(keepends=True)
    _, start, end = parse_frontmatter(text)
    if not start:
        block = "".join(f"{key}: {value}\n" for key, value in updates.items())
        return f"{FRONTMATTER_BOUNDARY}\n{block}{FRONTMATTER_BOUNDARY}\n\n{text}"

    remaining = dict(updates)
    result = []
    position = start
    while position < end:
        match = YAML_LINE.match(lines[position].rstrip("\n"))
        if not match or match.group(1) not in remaining:
            result.append(lines[position])
            position += 1
            continue
        key = match.group(1)
        result.append(f"{key}: {remaining.pop(key)}\n")
        position += 1
        # consome itens de lista YAML da chave substituida, senao ficam orfaos
        while position < end and re.match(r"^\s+-\s", lines[position]):
            position += 1

    extra = "".join(f"{key}: {value}\n" for key, value in remaining.items())
    return "".join(lines[:start]) + "".join(result) + extra + "".join(lines[end:])


def attribute(card_fields, sessions):
    """Devolve (sessoes atribuidas, base da atribuicao, motivo de vazio)."""
    branch = (card_fields.get("branch") or "").strip()
    repo = normalize_repo(card_fields.get("repo") or "")
    name = card_fields.get("_name") or ""

    if branch:
        chosen = [s for s in sessions if s["branch"] == branch and (not repo or not s["repo"] or s["repo"] == repo)]
        if chosen:
            return chosen, "branch", ""
        return [], "branch", f"nenhuma sessao com branch '{branch}'"

    needle = normalize(name)
    if needle:
        chosen = [s for s in sessions if needle in normalize(s["name"])]
        if chosen:
            return chosen, "nome", ""
        return [], "nome", f"nenhuma sessao com '{name}' no nome"

    return [], "nenhuma", "card sem branch e sem nome pesquisavel"


def summarize(sessions):
    totals = collections.Counter()
    for session in sessions:
        totals["sessoes"] += 1
        totals["tokens_in"] += session["tokens_in"]
        totals["tokens_out"] += session["tokens_out"]
        totals["cache_read"] += session["cache_read"]
        totals["duration_ms"] += session["duration_ms"]
        totals["calls"] += session["calls"]
        totals["last"] = max(totals["last"], session["last"]) if totals["last"] else session["last"]
    return totals


def read_card(path):
    text = path.read_text(encoding="utf-8-sig")
    fields, _, _ = parse_frontmatter(text)
    fields["_name"] = path.stem
    return text, fields


def build_card_report(path, root, since_override=None):
    text, fields = read_card(path)
    since = since_override or (fields.get("metricas_em") or "").strip() or None

    # O total de sessoes conta sessoes **distintas** ja atribuidas ao card, de
    # todo o historico — nao a soma dos deltas. Uma sessao que atravessa dois
    # `write` continua valendo 1; somar deltas inflaria a contagem.
    all_sessions = load_sessions(root)
    atribuidas, basis, reason = attribute(fields, all_sessions)

    novas, _, _ = attribute(fields, load_sessions(root, since))
    delta = summarize(novas)
    cumulative = {
        "sessoes": len(atribuidas),
        "tokens_in": int(fields.get("metricas_tokens_in") or 0) + delta["tokens_in"],
        "tokens_out": int(fields.get("metricas_tokens_out") or 0) + delta["tokens_out"],
        "modelo_min": round(float(fields.get("metricas_modelo_min") or 0) + delta["duration_ms"] / 60000, 1),
    }
    return {
        "card": str(path),
        "base": basis,
        "motivo": reason,
        "since": since,
        "delta": {
            "sessoes": len(novas),
            "chamadas": delta["calls"],
            "tokens_in": delta["tokens_in"],
            "tokens_out": delta["tokens_out"],
            "cache_read": delta["cache_read"],
            "modelo_min": round(delta["duration_ms"] / 60000, 1),
        },
        "cumulativo": cumulative,
        "ate": delta["last"] or (fields.get("metricas_em") or ""),
        "sessoes_atribuidas": [
            {"id": s["id"], "nome": s["name"][:70], "chamadas": s["calls"], "tokens_in": s["tokens_in"]}
            for s in atribuidas
        ],
        "texto": text,
        "campos": fields,
    }


def metrics_changed(report):
    """Ha algo novo a gravar? Consumo novo **ou** contagem de sessoes diferente."""
    campos = report["campos"]
    atual = (
        int(campos.get("metricas_sessoes") or 0),
        int(campos.get("metricas_tokens_in") or 0),
        int(campos.get("metricas_tokens_out") or 0),
        round(float(campos.get("metricas_modelo_min") or 0), 1),
    )
    cumulativo = report["cumulativo"]
    novo = (
        cumulativo["sessoes"],
        cumulativo["tokens_in"],
        cumulativo["tokens_out"],
        round(cumulativo["modelo_min"], 1),
    )
    return report["delta"]["chamadas"] > 0 or atual != novo


def write_metrics(report, path):
    if not metrics_changed(report):
        return False
    campos = {
        "metricas_sessoes": report["cumulativo"]["sessoes"],
        "metricas_tokens_in": report["cumulativo"]["tokens_in"],
        "metricas_tokens_out": report["cumulativo"]["tokens_out"],
        "metricas_modelo_min": report["cumulativo"]["modelo_min"],
        "metricas_em": report["ate"],
    }
    path.write_text(set_frontmatter(report["texto"], campos), encoding="utf-8", newline="")
    return True


def format_millions(value):
    return f"{value:,}".replace(",", ".")


def print_card(report, explain):
    print(f"Card: {report['card']}")
    print(f"Atribuicao: {report['base']}" + (f" ({report['motivo']})" if report["motivo"] else ""))
    if report["since"]:
        print(f"Contando a partir de: {report['since']}")
    print()
    delta, cum = report["delta"], report["cumulativo"]
    print(f"{'':22} {'nesta execucao':>16} {'acumulado':>16}")
    print("-" * 58)
    print(f"{'sessoes':22} {delta['sessoes']:>16} {cum['sessoes']:>16}")
    print(f"{'chamadas ao modelo':22} {delta['chamadas']:>16} {'':>16}")
    print(f"{'tokens de entrada':22} {format_millions(delta['tokens_in']):>16} {format_millions(cum['tokens_in']):>16}")
    print(f"{'tokens de saida':22} {format_millions(delta['tokens_out']):>16} {format_millions(cum['tokens_out']):>16}")
    print(f"{'tempo de modelo (min)':22} {delta['modelo_min']:>16} {cum['modelo_min']:>16}")
    if explain and report["sessoes_atribuidas"]:
        print("\nsessoes contabilizadas:")
        for session in report["sessoes_atribuidas"]:
            print(f"  {session['id'][:12]}  {session['chamadas']:>4} chamadas  {format_millions(session['tokens_in']):>14}  {session['nome']}")
    print("\n* tokens de entrada incluem o que o provedor reporta como cache;")
    print("  tempo de modelo e a soma das duracoes das chamadas, nao o relogio de parede.")


def print_scan(sessions, repo_filter, limit):
    chosen = [s for s in sessions if not repo_filter or s["repo"] == repo_filter]
    chosen.sort(key=lambda s: -s["tokens_in"])
    print(f"{'sessao':14} {'repo':32} {'branch':44} {'cham':>5} {'tokens in':>14} {'min':>7}")
    print("-" * 122)
    for session in chosen[:limit]:
        print(
            f"{session['id'][:12]:14} {session['repo'][:32]:32} {session['branch'][:44]:44} "
            f"{session['calls']:>5} {format_millions(session['tokens_in']):>14} {session['duration_ms']/60000:>7.1f}"
        )
    total_in = sum(s["tokens_in"] for s in chosen)
    total_ms = sum(s["duration_ms"] for s in chosen)
    print("-" * 122)
    print(f"{len(chosen)} sessoes | {format_millions(total_in)} tokens de entrada | {total_ms/60000:.0f} min de modelo")


def main():
    configure_stdout()
    parser = argparse.ArgumentParser(description="Tokens e tempo por card, a partir das sessoes locais do Copilot.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan = subparsers.add_parser("scan", help="lista as sessoes e o uso de cada uma")
    scan.add_argument("--repo", help="filtra por owner/repo")
    scan.add_argument("--limit", type=int, default=15)
    scan.add_argument("--root", help="raiz do session-state (padrao: ~/.copilot/session-state)")

    for name, help_text in (("card", "soma o uso do card"), ("write", "acumula o uso no frontmatter")):
        sub = subparsers.add_parser(name, help=help_text)
        sub.add_argument("--path", required=True, help="caminho do card")
        sub.add_argument("--since", help="conta so eventos depois deste timestamp ISO")
        sub.add_argument("--explain", action="store_true", help="lista as sessoes contabilizadas")
        sub.add_argument("--json", action="store_true", help="saida em JSON")
        sub.add_argument("--root", help="raiz do session-state")
        if name == "write":
            sub.set_defaults(write=True)

    args = parser.parse_args()
    root = Path(args.root) if args.root else state_root()

    if args.command == "scan":
        print_scan(load_sessions(root), normalize_repo(args.repo or ""), args.limit)
        return 0

    path = Path(args.path)
    if not path.is_file():
        print(f"card nao encontrado: {path}", file=sys.stderr)
        return 1

    report = build_card_report(path, root, args.since)
    if getattr(args, "write", False):
        report["gravado"] = write_metrics(report, path)

    if args.json:
        report.pop("texto", None)
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_card(report, args.explain)
        if getattr(args, "write", False):
            estado = "frontmatter atualizado" if report["gravado"] else "nada novo a gravar"
            print(f"\n{estado}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
