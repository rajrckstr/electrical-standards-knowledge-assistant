"""Structure-aware chunking for the Markdown calculation specs.

One chunk per heading section; a chunk never spans two sections.
Each chunk's embedded text starts with its heading path, and its metadata
comes from the YAML front matter plus the section heading.
"""

import hashlib
import re

import yaml

FRONT_MATTER_RE = re.compile(r"\A---\n(.*?)\n---\n", re.S)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)")
SECTION_HEADING_RE = re.compile(r"^([A-Z]+-\d+)\s*·\s*(.+)$")  # "NSI-01 · Source impedance magnitude"
DOC_TYPE = "calc_spec"


def split_front_matter(md):
    """Return (front-matter dict, body without the front matter)."""
    m = FRONT_MATTER_RE.match(md)
    if not m:
        return {}, md
    return yaml.safe_load(m.group(1)) or {}, md[m.end():]


def chunk_markdown(md):
    """Split Markdown at every heading (the learner's design).

    Returns [{"text": body, "path": [(level, heading), ...]}], where path holds
    the headings above the body, outermost first. Lines inside ``` code fences
    are never treated as headings.
    """
    out, path, buf = [], {}, []
    in_fence = False

    def flush():
        body = "\n".join(buf).strip()
        if body:
            out.append({"text": body, "path": [(k, path[k]) for k in sorted(path)]})
        buf.clear()

    for line in md.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            buf.append(line)
            continue
        m = None if in_fence else HEADING_RE.match(line)
        if m:
            flush()
            lvl = len(m.group(1))
            path = {k: v for k, v in path.items() if k < lvl}
            path[lvl] = m.group(2).strip()
        else:
            buf.append(line)
    flush()
    return out


def chunk_id(source, text):
    """Deterministic id from CONTENT: same text from the same file -> same id -> re-running cannot duplicate."""
    norm = re.sub(r"\s+", " ", text).strip().lower()
    return hashlib.sha1(f"{source}|{norm}".encode()).hexdigest()[:16]


def build_chunks(md, source):
    """Turn one Markdown file into chunk records: {"chunk_id", "text", "metadata"}.

    source is the file name, e.g. "01_network_supply_impedance.md".
    """
    meta, body = split_front_matter(md)
    doc_id = meta["doc_id"]
    # YAML may parse list entries as numbers, so keep every standard as text.
    standards = [str(s) for s in (meta.get("standards_cited_in_sources") or [])]

    chunks = []
    for raw in chunk_markdown(body):
        headings = [h for _, h in raw["path"]]
        section = [h for lvl, h in raw["path"] if lvl >= 2]
        if section:
            m = SECTION_HEADING_RE.match(section[-1])
            if not m:
                raise ValueError(f"{source}: section heading has no id like 'NSI-01 · …': {section[-1]!r}")
            section_id, section_title = m.group(1), m.group(2).strip()
        else:  # text under the '#' title, before the first '##'
            section_id = f"{doc_id}-intro"
            section_title = headings[-1] if headings else meta.get("title", "")

        text = " > ".join(headings) + "\n\n" + raw["text"] if headings else raw["text"]
        cid = chunk_id(source, text)
        chunks.append({
            "chunk_id": cid,
            "text": text,
            "metadata": {
                "doc_id": doc_id,
                "title": meta.get("title", ""),
                "chunk_id": cid,
                "section_id": section_id,
                "section_title": section_title,
                "standards": standards,
                "microservice": meta.get("microservice", ""),
                "doc_type": DOC_TYPE,
                "source": source,
            },
        })
    return chunks
