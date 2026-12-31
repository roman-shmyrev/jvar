"""wordfile.py: what a .docx keeps about its making. The XML follows files saved by Word 16 (31.12.2026)."""
import docx
from docx.enum.style import WD_STYLE_TYPE
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from jvar_verify import teach, wordfile

LONG = "Влажность зерна определяли высушиванием до постоянной массы и сравнивали с показаниями прибора в трёх повторностях. " * 5


def _par(d, text, default=None, own=None, par="00F12C76", style=None):
    p = d.add_paragraph(style=style)
    r = p.add_run(text)
    p._p.set(qn("w:rsidR"), par)            # comes from the template, the same in unrelated files
    if default:
        p._p.set(qn("w:rsidRDefault"), default)
    if own:
        r._r.set(qn("w:rsidR"), own)
    return p


def test_sessions_are_counted_by_words_of_the_text(tmp_path):
    d = docx.Document()
    _par(d, "один два три четыре пять шесть", default="00AAAA01")
    _par(d, "семь восемь", default="00AAAA01", own="00AAAA02")
    d.save(tmp_path / "a.docx")
    t = wordfile.trace(tmp_path / "a.docx")
    assert t["sessions"] == 2 and t["largest_session"] == {"words": 6, "share": 0.75}
    assert "00F12C76" not in t["_sessions"]


def test_no_sessions_is_not_a_figure(tmp_path):
    d = docx.Document(); d.add_paragraph("Текст без номеров сеансов."); d.save(tmp_path / "a.docx")
    t = wordfile.trace(tmp_path / "a.docx")
    assert t["sessions"] == 0 and t["largest_session"] is None and not t["fast"] and t["signs"] == []
    assert wordfile.trace("work.pdf") is None and wordfile.trace("work.txt") is None


def test_chat_styles_used_and_left_behind(tmp_path):
    d = docx.Document()
    for n in ("ds-markdown-paragraph", "font-claude-response-body", "ng-star-inserted"):
        d.styles.add_style(n, WD_STYLE_TYPE.PARAGRAPH)
    _par(d, "Своё введение.")
    _par(d, "Абзац из чата о влажности.", style="ds-markdown-paragraph")
    _par(d, "Абзац с сайта.", style="ng-star-inserted")
    d.save(tmp_path / "a.docx")
    t = wordfile.trace(tmp_path / "a.docx")
    s = {x["bot"]: x for x in t["signs"]}
    assert set(s) == {"DeepSeek", "Claude"}                       # Gemini's style is shared with other sites
    assert s["DeepSeek"]["words"] == 5 and s["DeepSeek"]["paragraph"] == 1 and "Абзац из чата" in s["DeepSeek"]["quote"]
    assert s["Claude"]["words"] == 0 and s["Claude"]["quote"] == "" and s["Claude"]["paragraph"] is None
    assert t["web_styles"] == [{"style": "ng-star-inserted", "words": 3}]
    w = teach.analyse(tmp_path / "a.docx", online=False)
    assert sorted(x["bot"] for x in w["ai_signs"]) == ["Claude", "DeepSeek"]
    assert "_sessions" not in teach.public(w) and "_sessions" not in teach.public(w)["word_file"]


def test_tag_hidden_behind_a_link(tmp_path):
    d = docx.Document()
    for shown in ("сайт ФАО", "https://www.fao.org/?utm_source=chatgpt.com"):
        p = d.add_paragraph("См. ")
        h = OxmlElement("w:hyperlink")
        h.set(qn("r:id"), d.part.relate_to("https://www.fao.org/?utm_source=chatgpt.com", RT.HYPERLINK, is_external=True))
        r = OxmlElement("w:r"); t = OxmlElement("w:t"); t.text = shown; r.append(t); h.append(r); p._p.append(h)
    d.save(tmp_path / "a.docx")
    w = teach.analyse(tmp_path / "a.docx", online=False)
    assert [(s["kind"], s["bot"]) for s in w["ai_signs"]] == [("chat_marker", "ChatGPT"), ("word_link", "ChatGPT")]


def test_works_from_one_file_and_a_common_form(tmp_path):
    def work(name, sessions):
        d = docx.Document(); d.add_heading("Введение", 1)
        for s in sessions:
            _par(d, LONG, default=s)
        d.save(tmp_path / name)
        return tmp_path / name
    a = work("a.docx", ["00AAAA01", "00AAAA02"]); b = work("b.docx", ["00AAAA01", "00BBBB02"]); c = work("c.docx", ["00CCCC01"])
    ws = [teach.analyse(p, online=False) for p in (a, b, c)]
    got = teach.same_file(ws)
    assert [(x["a"], x["b"], x["sessions"]) for x in got] == [("a.docx", "b.docx", 1)]
    assert teach.same_file(ws, [work("form.docx", ["00AAAA01"])]) == []


def test_faster_than_typing(tmp_path):
    from docx.opc.packuri import PackURI
    from docx.opc.part import Part
    for minutes, fast in ((9, True), (600, False), (0, False)):
        d = docx.Document()
        for _ in range(16):
            d.add_paragraph(LONG)
        app = next((p for p in d.part.package.iter_parts() if str(p.partname) == "/docProps/app.xml"), None)
        xml = f"<Properties><TotalTime>{minutes}</TotalTime><Application>Microsoft Office Word</Application></Properties>".encode()
        if app is None:
            app = Part(PackURI("/docProps/app.xml"), "application/xml", xml, d.part.package); d.part.package.relate_to(app, RT.EXTENDED_PROPERTIES)
        app._blob = xml
        d.save(tmp_path / "a.docx")
        t = wordfile.trace(tmp_path / "a.docx")
        assert (t["minutes"], t["fast"]) == (minutes, fast)
