from datetime import date

from app.collectors.academic import parse_europepmc, parse_medrxiv
from app.collectors.feeds import parse_feed, short_id
from app.sources import SourceConfig, parse_sources

YT = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/"
      xmlns="http://www.w3.org/2005/Atom">
 <title>Canal Teste</title>
 <entry>
  <id>yt:video:abc123</id>
  <yt:videoId>abc123</yt:videoId>
  <title>Como a IA está mudando a radiologia</title>
  <link rel="alternate" href="https://www.youtube.com/watch?v=abc123"/>
  <published>2026-12-01T12:00:00+00:00</published>
  <media:group>
   <media:title>Como a IA está mudando a radiologia</media:title>
   <media:thumbnail url="https://i.ytimg.com/vi/abc123/hqdefault.jpg" width="480" height="360"/>
   <media:description>Uma conversa sobre inteligência artificial em exames de imagem.</media:description>
  </media:group>
 </entry>
</feed>"""

GNEWS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>Google News</title>
 <item>
  <title>Hospital usa inteligência artificial para triagem - Folha de S.Paulo</title>
  <link>https://news.google.com/rss/articles/XYZ</link>
  <guid isPermaLink="false">XYZ</guid>
  <pubDate>Tue, 02 Dec 2026 10:00:00 GMT</pubDate>
  <description>&lt;a href="https://x"&gt;Hospital usa inteligência artificial para triagem&lt;/a&gt; Folha</description>
  <source url="https://www.folha.uol.com.br">Folha de S.Paulo</source>
 </item>
</channel></rss>"""


def cfg(**kw):
    base = dict(id="src", name="Fonte", type="rss", kind="noticia", lang="pt", weight=12)
    return SourceConfig(**{**base, **kw})


def test_youtube_feed():
    items = parse_feed(YT, cfg(id="yt-teste", name="Canal Teste", type="youtube", kind="video",
                               channel_id="UC1"))
    (it,) = items
    assert it.source_id == "abc123" and it.kind == "video" and it.source_name == "Canal Teste"
    assert it.image_url == "https://i.ytimg.com/vi/abc123/hqdefault.jpg"
    assert "inteligência artificial" in it.abstract
    assert it.published_at == date(2026, 12, 1)


def test_google_news_strips_outlet_and_echo():
    (it,) = parse_feed(GNEWS, cfg(type="google_news", name="Google Notícias"))
    assert it.title == "Hospital usa inteligência artificial para triagem"
    assert it.source_name == "Folha de S.Paulo"
    assert it.abstract == ""  # a descrição só repetia a manchete


def test_short_id_hashes_long_ids():
    assert short_id("abc") == "abc"
    assert len(short_id("https://example.com/" + "x" * 200)) == 40


def test_europepmc_and_medrxiv_parsers():
    epmc = {"resultList": {"result": [
        {"id": "PPR1", "source": "PPR", "doi": "10.1101/x", "title": "LLM triage.", "authorString": "Silva A, Souza B.",
         "firstPublicationDate": "2026-12-01", "abstractText": "<p>Large language model.</p>",
         "bookOrReportDetails": {"publisher": "medRxiv"}},
        {"id": "123", "source": "MED", "pmid": "123", "title": "AI ECG", "firstPublicationDate": "2026-11-30",
         "journalInfo": {"journal": {"title": "Circulation"}}},
    ]}}
    a, b = parse_europepmc(epmc, cfg(type="europepmc", kind="artigo", lang="en"))
    assert (a.kind, a.url, a.journal, a.authors) == ("preprint", "https://doi.org/10.1101/x", "medRxiv",
                                                    ["Silva A", "Souza B"])
    assert a.abstract == "Large language model." and a.title == "LLM triage"
    assert (b.kind, b.url, b.journal) == ("artigo", "https://pubmed.ncbi.nlm.nih.gov/123/", "Circulation")

    mx = {"messages": [{"total": 1}], "collection": [
        {"doi": "10.1101/2026.12.01.1", "title": "Deep learning for sepsis", "authors": "Lee, K.; Kim, J.",
         "date": "2026-12-01", "version": "2", "abstract": "We trained a model."}]}
    (m,) = parse_medrxiv(mx, cfg(type="medrxiv", kind="preprint", lang="en"))
    assert m.url == "https://www.medrxiv.org/content/10.1101/2026.12.01.1v2" and m.kind == "preprint"


def test_parse_sources_validation():
    ok = parse_sources({"sources": [{"id": "a", "name": "A", "type": "youtube", "kind": "video",
                                     "channel_id": "UC1", "weight": 99}]})
    assert ok[0].weight == 30  # limitado a 0-30
    for bad in ({"id": "a", "type": "xpto", "kind": "video"},
                {"id": "a", "type": "rss", "kind": "video"},  # rss sem url
                {"id": "a", "type": "rss", "kind": "blog", "url": "u"}):
        try:
            parse_sources({"sources": [bad]})
        except ValueError:
            continue
        raise AssertionError(f"deveria rejeitar {bad}")
