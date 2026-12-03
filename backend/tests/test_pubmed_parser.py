from datetime import date

from app.collectors.pubmed import parse_efetch_xml

XML = """<?xml version="1.0"?>
<PubmedArticleSet>
 <PubmedArticle>
  <MedlineCitation>
   <PMID Version="1">12345</PMID>
   <Article>
    <Journal><JournalIssue><PubDate><Year>2026</Year><Month>Nov</Month></PubDate></JournalIssue>
     <Title>Nature Medicine</Title></Journal>
    <ArticleTitle>AI for <i>sepsis</i> prediction.</ArticleTitle>
    <Abstract>
     <AbstractText Label="BACKGROUND">Sepsis is deadly.</AbstractText>
     <AbstractText Label="RESULTS">The model worked.</AbstractText>
    </Abstract>
    <AuthorList>
     <Author><LastName>Silva</LastName><Initials>AB</Initials></Author>
     <Author><CollectiveName>Grupo X</CollectiveName></Author>
    </AuthorList>
   </Article>
  </MedlineCitation>
 </PubmedArticle>
 <PubmedArticle>
  <MedlineCitation>
   <PMID>999</PMID>
   <Article>
    <Journal><JournalIssue><PubDate><MedlineDate>2026 Oct-Dec</MedlineDate></PubDate></JournalIssue></Journal>
    <ArticleTitle>No abstract</ArticleTitle>
    <ArticleDate><Year>2026</Year><Month>12</Month><Day>01</Day></ArticleDate>
   </Article>
  </MedlineCitation>
 </PubmedArticle>
</PubmedArticleSet>"""


def test_parse():
    a, b = parse_efetch_xml(XML)
    assert a.source_id == "12345" and a.url == "https://pubmed.ncbi.nlm.nih.gov/12345/"
    assert a.title == "AI for sepsis prediction."
    assert a.abstract == "BACKGROUND: Sepsis is deadly. RESULTS: The model worked."
    assert a.authors == ["Silva AB", "Grupo X"]
    assert a.journal == "Nature Medicine"
    assert a.published_at == date(2026, 11, 1)
    assert b.abstract == "" and b.journal is None and b.authors == []
    assert b.published_at == date(2026, 12, 1)  # ArticleDate tem prioridade
