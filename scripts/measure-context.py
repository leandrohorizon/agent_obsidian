#!/usr/bin/env python3
"""Mede o custo de contexto do fluxo do Agent Obsidian.

Tres subcomandos:

  budget   Quanto cada perfil de carregamento de `guidelines/` custa, em bytes.
           Os perfis vem do bloco `<!-- context-matrix ... -->` de
           `guidelines/conduct.md`; "legacy" soma todos os arquivos da pasta,
           que era a regra anterior.

  card     Tamanho de cada secao de um card: o que a leitura enxuta de
           `guidelines/IA best practices.md` §6 carrega e o que omite.

  session  Metricas de uma conversa exportada do VS Code (`chat.json`):
           requisicoes, chamadas de ferramenta, tokens de prompt por requisicao
           e leituras repetidas de arquivo.

Uso:
  python scripts/measure-context.py budget [--vault PATH] [--card PATH] [--lean]
                                           [--operational git,shell] [--agreements commit-language]
                                           [--profile NOME] [--json]
  python scripts/measure-context.py card --path CARD [--json]
  python scripts/measure-context.py session --chat PATH [--top N] [--json]

Somente leitura: nao escreve em nenhum arquivo.
"""

import argparse
import collections
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

MATRIX_PATTERN = re.compile(r"<!--\s*context-matrix(.*?)-->", re.DOTALL)
HEADING_PATTERN = re.compile(r"^#{2,3} ")
CHECKBOX_PATTERN = re.compile(r"^\s*- \[( |x|X)\]")
CHARS_PER_TOKEN = 4
MEDIA_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".pdf"}

PROFILES = [
    ("contexto (card, sem codigo)", ("always", "card")),
    ("execucao (implementation)", ("always", "card", "code")),
    ("commit (implementation)", ("always", "card", "code", "commit")),
    ("review-pr", ("always", "card", "code")),
]

DISCUSSION_SECTIONS = {"discussoes", "discussao", "discussions"}
TASK_SECTIONS = {"tarefas", "tarefas pendentes", "tasks"}


class MatrixError(Exception):
    """context-matrix invalido: grupo ausente ou arquivo que nao existe."""


def configure_stdout():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def kb(size):
    return round(size / 1024, 1)


def tokens(size):
    return int(round(size / CHARS_PER_TOKEN))


def byte_size(text):
    return len(text.encode("utf-8"))


def read_text(path):
    return Path(path).read_text(encoding="utf-8", errors="replace")


def normalize(text):
    without_accents = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(without_accents.lower().split())


def parse_matrix(conduct_path):
    """Le o bloco context-matrix de conduct.md -> {grupo: [arquivos]}."""
    match = MATRIX_PATTERN.search(read_text(conduct_path))
    if not match:
        return None

    groups = {}
    for line in match.group(1).splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, files = line.split("=", 1)
        groups[name.strip()] = [item.strip() for item in files.split(",") if item.strip()]
    return groups


def all_guidelines(vault_path):
    guidelines_dir = vault_path / "guidelines"
    return sorted(p for p in guidelines_dir.rglob("*.md") if p.is_file())


def memory_files(vault_path, axis):
    folder = vault_path / "condensed memory" / axis
    return sorted(p for p in folder.glob("*.md") if p.is_file()) if folder.is_dir() else []


def split_names(value):
    return [name.strip() for name in (value or "").split(",") if name.strip()]


def select_memory(vault_path, axis, names, label):
    available = {path.stem: path for path in memory_files(vault_path, axis)}
    unknown = [name for name in names if name not in available]
    if unknown:
        print(f"{label} inexistentes: {', '.join(unknown)}", file=sys.stderr)
    selected = [available[name] for name in names if name in available]
    total = sum(path.stat().st_size for path in available.values())
    return selected, total


def profile_files(matrix, groups):
    names = []
    for group in groups:
        if group not in matrix:
            raise MatrixError(f"grupo '{group}' ausente no context-matrix")
        names.extend(matrix[group])
    return sorted(set(names), key=str.lower)


def build_guideline_rows(vault_path, matrix):
    rows = []
    for label, groups in PROFILES:
        selected = profile_files(matrix, groups)
        missing = [name for name in selected if not (vault_path / "guidelines" / name).is_file()]
        if missing:
            raise MatrixError(
                "context-matrix cita arquivo inexistente em guidelines/: " + ", ".join(missing)
            )
        size = sum((vault_path / "guidelines" / name).stat().st_size for name in selected)
        rows.append(
            {
                "perfil": label,
                "arquivos": selected,
                "count": len(selected),
                "kb": kb(size),
                "tokens_estimados": tokens(size),
            }
        )
    return rows


def build_budget(vault_path, card_path, lean, operational_areas, agreement_themes, profile_name):
    conduct = vault_path / "guidelines" / "conduct.md"
    matrix = parse_matrix(conduct)
    if matrix is None:
        print(f"nenhum bloco context-matrix em {conduct}", file=sys.stderr)
        return None

    try:
        rows = build_guideline_rows(vault_path, matrix)
    except MatrixError as error:
        print(error, file=sys.stderr)
        return None

    guidelines = all_guidelines(vault_path)
    guidelines_bytes = sum(path.stat().st_size for path in guidelines)

    result = {
        "perfis": rows,
        "legacy": {
            "perfil": "legacy (pasta inteira)",
            "arquivos": [path.name for path in guidelines],
            "count": len(guidelines),
            "kb": kb(guidelines_bytes),
            "tokens_estimados": tokens(guidelines_bytes),
        },
        "matriz": matrix,
    }

    areas = split_names(operational_areas)
    themes = split_names(agreement_themes)
    if card_path or areas or themes:
        result["carga"] = build_session_load(vault_path, rows, card_path, lean, areas, themes, profile_name)

    return result


def build_session_load(vault_path, rows, card_path, lean, areas, themes, profile_name):
    selected_areas, operational_total = select_memory(vault_path, "operational", areas, "areas operacionais")
    operational_selected = sum(path.stat().st_size for path in selected_areas)
    selected_themes, agreements_total = select_memory(vault_path, "agreements", themes, "temas de acordo")
    agreements_selected = sum(path.stat().st_size for path in selected_themes)

    card_total = 0
    card_lean = 0
    if card_path and card_path.is_file():
        analysis = analyze_card(card_path)
        card_total = analysis["total_bytes"]
        card_lean = analysis["kept_bytes"]
    card_used = card_lean if lean else card_total

    chosen = next((row for row in rows if row["perfil"].startswith(profile_name)), None)
    if chosen is None:
        print(f"perfil '{profile_name}' nao encontrado", file=sys.stderr)
        chosen = rows[0]

    guidelines_selected = int(round(chosen["kb"] * 1024))
    guidelines_total = sum(path.stat().st_size for path in all_guidelines(vault_path))
    before = guidelines_total + operational_total + agreements_total + card_total
    after = guidelines_selected + operational_selected + agreements_selected + card_used

    return {
        "perfil": chosen["perfil"],
        "areas_operacionais": [path.name for path in selected_areas],
        "operational_disponivel_kb": kb(operational_total),
        "temas_de_acordo": [path.name for path in selected_themes],
        "agreements_disponivel_kb": kb(agreements_total),
        "card_cheio_kb": kb(card_total),
        "card_enxuto_kb": kb(card_lean),
        "card_usado": "enxuto" if lean else "cheio",
        "antes_kb": kb(before),
        "depois_kb": kb(after),
        "reducao_kb": kb(before - after),
        "reducao_percentual": round((before - after) / before * 100, 1) if before else 0,
    }


def split_sections(lines):
    """Divide o texto em secoes por heading, ignorando headings dentro de fence."""
    sections = []
    current = {"nome": "frontmatter", "linhas": []}
    in_fence = False

    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            current["linhas"].append(line)
            continue
        if not in_fence and HEADING_PATTERN.match(line):
            sections.append(current)
            current = {"nome": line.strip(), "linhas": []}
            continue
        current["linhas"].append(line)
    sections.append(current)
    return sections


def pending_only(lines):
    return [line for line in lines if not (CHECKBOX_PATTERN.match(line) and CHECKBOX_PATTERN.match(line).group(1).strip())]


def analyze_card(card_path):
    """Divide o card em secoes e mede o que a leitura enxuta (§6) carrega."""
    sections = split_sections(read_text(card_path).splitlines(keepends=True))

    rows = []
    total = 0
    kept_total = 0
    for section in sections:
        size = byte_size("".join(section["linhas"]))
        total += size
        nome = normalize(section["nome"].lstrip("#").strip())

        if nome in DISCUSSION_SECTIONS:
            rows.append(
                {"secao": section["nome"], "bytes": size, "bytes_lido": 0, "kb": kb(size), "kb_lido": 0.0}
            )
            continue

        if nome in TASK_SECTIONS:
            kept = byte_size("".join(pending_only(section["linhas"])))
            kept_total += kept
            rows.append(
                {
                    "secao": section["nome"],
                    "bytes": size,
                    "bytes_lido": kept,
                    "kb": kb(size),
                    "kb_lido": kb(kept),
                    "tarefas": True,
                }
            )
            continue

        kept_total += size
        rows.append(
            {"secao": section["nome"], "bytes": size, "bytes_lido": size, "kb": kb(size), "kb_lido": kb(size)}
        )

    return {
        "card": str(card_path),
        "total_bytes": total,
        "kept_bytes": kept_total,
        "reducao_percentual": round((total - kept_total) / total * 100, 1) if total else 0,
        "secoes": rows,
    }


def print_card(analysis):
    print(f"Card: {analysis['card']}")
    print()
    print(f"{'secao':46} {'KB':>8} {'KB lidos':>9}  leitura enxuta")
    print("-" * 90)
    for row in analysis["secoes"]:
        if row.get("tarefas"):
            status = (
                "todas concluidas"
                if row["bytes_lido"] == 0
                else ("so pendentes" if row["bytes_lido"] < row["bytes"] else "")
            )
        elif row["bytes_lido"] == 0:
            status = "omitida"
        else:
            status = ""
        print(f"{row['secao'][:46]:46} {row['kb']:>8} {row['kb_lido']:>9}  {status}")
    print("-" * 90)
    print(
        f"{'total':46} {kb(analysis['total_bytes']):>8} {kb(analysis['kept_bytes']):>9}"
        f"  reducao {analysis['reducao_percentual']}%"
    )


def build_lean_view(card_path, section=None):
    """Emite a leitura enxuta do card: secoes canonicas e so as tarefas pendentes."""
    text = read_text(card_path)
    sections = split_sections(text.splitlines(keepends=True))

    if section:
        wanted = normalize(section)
        selected = [s for s in sections if normalize(s["nome"].lstrip("#").strip()).startswith(wanted)]
        if not selected:
            return None, 0, 0
        body = "".join(f'{s["nome"]}\n' + "".join(s["linhas"]) for s in selected)
        return body, byte_size(body), byte_size(body)

    parts = []
    omitted = []

    def emit(item):
        if item["nome"] != "frontmatter":
            parts.append(item["nome"] + "\n")
        parts.append("".join(item["linhas"]))

    for item in sections:
        nome = normalize(item["nome"].lstrip("#").strip())
        size = byte_size("".join(item["linhas"]))
        if nome in DISCUSSION_SECTIONS:
            omitted.append(f"{item['nome']} ({kb(size)} KB)")
            continue
        if nome in TASK_SECTIONS:
            lines = pending_only(item["linhas"])
            done = len(item["linhas"]) - len(lines)
            emit({"nome": item["nome"], "linhas": lines})
            if done:
                omitted.append(f"{done} tarefas concluidas")
            continue
        emit(item)

    body = "".join(parts)
    if omitted:
        body = body.rstrip("\n") + "\n\n<!-- leitura enxuta: omitido — " + "; ".join(omitted) + " -->\n"

    return body, byte_size(body), byte_size(text)


def print_budget(result):
    print("Carregamento de diretrizes")
    print()
    print(f"{'perfil':32} {'arq':>4} {'KB':>8} {'tokens*':>9}   vs legacy")
    print("-" * 78)
    legacy = result["legacy"]
    for row in result["perfis"]:
        delta = row["kb"] - legacy["kb"]
        percent = (delta / legacy["kb"] * 100) if legacy["kb"] else 0
        print(
            f"{row['perfil']:32} {row['count']:>4} {row['kb']:>8} {row['tokens_estimados']:>9}"
            f"   {delta:>+8.1f} KB ({percent:>+5.1f}%)"
        )
    print(f"{legacy['perfil']:32} {legacy['count']:>4} {legacy['kb']:>8} {legacy['tokens_estimados']:>9}")
    print()
    print("* estimativa: bytes / 4. Nao e a contagem do provedor.")

    carga = result.get("carga")
    if carga:
        print()
        print("Carga da sessao (diretrizes + memoria operacional + acordos + card)")
        print()
        print(
            f"  antes .... {carga['antes_kb']:>7.1f} KB  (diretrizes: pasta inteira;"
            f" operacional: {carga['operational_disponivel_kb']} KB;"
            f" acordos: {carga['agreements_disponivel_kb']} KB; card: {carga['card_cheio_kb']} KB)"
        )
        print(
            f"  depois ... {carga['depois_kb']:>7.1f} KB  (diretrizes: {carga['perfil']};"
            f" operacional: {', '.join(carga['areas_operacionais']) or 'nenhuma'};"
            f" acordos: {', '.join(carga['temas_de_acordo']) or 'nenhum'};"
            f" card: {carga['card_usado']})"
        )
        print(
            f"  reducao .. {carga['reducao_kb']:>7.1f} KB  ({carga['reducao_percentual']}%)"
        )


def tool_output_chars(tool):
    output = (tool.get("resultDetails") or {}).get("output")
    if isinstance(output, str):
        return len(output)
    if isinstance(output, list):
        return sum(len(item.get("value", "")) for item in output if isinstance(item, dict))
    return 0


def tool_input(tool):
    raw = (tool.get("resultDetails") or {}).get("input")
    if not isinstance(raw, str):
        return {}
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def message_text(value):
    if isinstance(value, dict):
        return value.get("value") or ""
    return value if isinstance(value, str) else ""


def build_session(chat_path):
    requests = json.loads(read_text(chat_path)).get("requests") or []

    calls = collections.Counter()
    output_chars = collections.Counter()
    reads = collections.Counter()
    read_chars = collections.Counter()
    invocations = collections.Counter()
    media_reads = 0
    media_chars = 0
    prompt_tokens = []
    calls_per_request = []

    for request in requests:
        response = request.get("response") or []
        tools = [item for item in response if isinstance(item, dict) and item.get("toolId")]
        calls_per_request.append(len(tools))
        prompt_tokens.append(int(request.get("promptTokens") or 0))

        for tool in tools:
            tool_id = tool.get("toolId")
            calls[tool_id] += 1
            chars = tool_output_chars(tool)
            output_chars[tool_id] += chars
            message = message_text(tool.get("invocationMessage"))
            if message:
                invocations[message] += 1

            path = tool_input(tool).get("path")
            if path and tool_id in ("view", "grep"):
                reads[path] += 1
                read_chars[path] += chars
                if Path(path).suffix.lower() in MEDIA_SUFFIXES:
                    media_reads += 1
                    media_chars += chars

    return {
        "requisicoes": len(requests),
        "chamadas_ferramenta": sum(calls.values()),
        "chamadas_por_ferramenta": dict(calls.most_common()),
        "chamadas_por_requisicao": calls_per_request,
        "prompt_tokens_por_requisicao": prompt_tokens,
        "prompt_tokens_total": sum(prompt_tokens),
        "prompt_tokens_maximo": max(prompt_tokens) if prompt_tokens else 0,
        "arquivos_lidos": len(reads),
        "leituras_totais": sum(reads.values()),
        "caracteres_retornados_por_ferramenta": dict(output_chars.most_common()),
        "caracteres_retornados_total": sum(output_chars.values()),
        "leituras_de_midia": media_reads,
        "caracteres_de_midia": media_chars,
        "leituras_repetidas": [
            {"arquivo": path, "leituras": count, "caracteres": read_chars[path]}
            for path, count in sorted(reads.items(), key=lambda item: (-item[1], -read_chars[item[0]]))
            if count > 1
        ],
        "invocacoes_repetidas": [
            {"chamada": message, "vezes": count}
            for message, count in invocations.most_common()
            if count > 1
        ],
    }


def print_session(result, top):
    repeated = result["leituras_repetidas"]
    print("Metricas da conversa")
    print()
    print(f"requisicoes .............. {result['requisicoes']}")
    print(f"chamadas de ferramenta ... {result['chamadas_ferramenta']}")
    print(
        f"tokens de prompt ......... total {result['prompt_tokens_total']} | "
        f"maximo {result['prompt_tokens_maximo']}"
    )
    print(f"arquivos lidos ........... {result['arquivos_lidos']} distintos, {result['leituras_totais']} leituras")
    print(
        f"midia .................... {result['leituras_de_midia']} leituras, "
        f"{kb(result['caracteres_de_midia'])} KB de texto retornado"
    )
    print()

    print("chamadas por ferramenta")
    for name, count in list(result["chamadas_por_ferramenta"].items())[:top]:
        print(f"  {count:>5}  {name}")
    print()

    print("tokens de prompt por requisicao")
    print("  " + ", ".join(str(value) for value in result["prompt_tokens_por_requisicao"]))
    print()

    print(f"leituras repetidas (top {top})")
    for item in repeated[:top]:
        print(f"  {item['leituras']:>3}x {item['caracteres']:>9} chars  {item['arquivo']}")
    print()

    print(f"maior volume por leitura unica (top {top})")
    for item in sorted(repeated, key=lambda row: -row["caracteres"])[:top]:
        print(f"  {item['caracteres']:>9} chars {item['leituras']:>3}x  {item['arquivo']}")
    print()

    print(f"invocacoes identicas repetidas (top {top})")
    for item in result["invocacoes_repetidas"][:top]:
        line = item["chamada"][:100].replace("\n", " ")
        print(f"  {item['vezes']:>3}x  {line}")
    print()
    print("caracteres retornados por ferramenta")
    for name, chars in result["caracteres_retornados_por_ferramenta"].items():
        print(f"  {kb(chars):>10} KB  {name}")


def main():
    configure_stdout()
    parser = argparse.ArgumentParser(description="Mede o custo de contexto do fluxo do Agent Obsidian.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    budget = subparsers.add_parser("budget", help="bytes por perfil de carregamento de guidelines/")
    budget.add_argument("--vault", help="raiz do vault (padrao: $OBSIDIAN_VAULT_PATH ou a raiz do repositorio)")
    budget.add_argument("--card", help="card a incluir na carga da sessao")
    budget.add_argument("--lean", action="store_true", help="contar o card pela leitura enxuta (§6)")
    budget.add_argument("--operational", help="areas operacionais incluidas, separadas por virgula (ex: git,shell)")
    budget.add_argument("--agreements", help="temas de acordo carregados, separados por virgula (ex: commit-language)")
    budget.add_argument("--profile", default="execucao", help="perfil usado na carga da sessao (padrao: execucao)")
    budget.add_argument("--json", action="store_true", help="saida em JSON")

    card = subparsers.add_parser("card", help="tamanho por secao de um card")
    card.add_argument("--path", required=True, help="caminho do card")
    card.add_argument("--json", action="store_true", help="saida em JSON")

    view = subparsers.add_parser("view", help="emite a leitura enxuta do card")
    view.add_argument("--path", required=True, help="caminho do card")
    view.add_argument("--section", help="emite apenas a secao indicada (releitura antes de editar)")

    session = subparsers.add_parser("session", help="metricas de um chat.json exportado")
    session.add_argument("--chat", required=True, help="caminho do chat.json")
    session.add_argument("--top", type=int, default=10, help="itens por lista (padrao: 10)")
    session.add_argument("--json", action="store_true", help="saida em JSON")

    args = parser.parse_args()

    if args.command == "budget":
        vault = Path(args.vault or os.environ.get("OBSIDIAN_VAULT_PATH") or Path(__file__).resolve().parents[1])
        result = build_budget(
            vault,
            Path(args.card) if args.card else None,
            args.lean,
            args.operational,
            args.agreements,
            args.profile,
        )
        if result is None:
            return 1
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print_budget(result)
        return 0

    if args.command == "card":
        analysis = analyze_card(Path(args.path))
        if args.json:
            print(json.dumps(analysis, ensure_ascii=False, indent=2))
        else:
            print_card(analysis)
        return 0

    if args.command == "view":
        body, kept, total = build_lean_view(Path(args.path), args.section)
        if body is None:
            print(f"secao '{args.section}' nao encontrada", file=sys.stderr)
            return 1
        sys.stdout.write(body)
        if not args.section:
            percent = round(kept / total * 100) if total else 0
            sys.stdout.write(f"\n<!-- leitura enxuta: {kb(kept)} KB de {kb(total)} KB ({percent}%) -->\n")
        return 0

    result = build_session(Path(args.chat))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print_session(result, args.top)
    return 0


if __name__ == "__main__":
    sys.exit(main())
