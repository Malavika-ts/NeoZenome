
import xml.etree.ElementTree as ET

from app.connectors.sources import PubMedConnector


def test_pubmed_doi_ignores_nested_reference_doi():
    xml = """\
    <PubmedArticle>
        <MedlineCitation>
            <PMID>42637135</PMID>
            <Article>
                <ArticleTitle>
                    Preclinical evaluation of trastuzumab deruxtecan
                    in a new HER2+ leptomeningeal colonization model.
                </ArticleTitle>
                <Journal>
                    <JournalIssue>
                        <PubDate>
                            <Year>2026</Year>
                        </PubDate>
                    </JournalIssue>
                    <Title>Cancer Letters</Title>
                </Journal>
            </Article>
        </MedlineCitation>
        <PubmedData>
            <ArticleIdList>
                <ArticleId IdType="pubmed">42637135</ArticleId>
                <ArticleId IdType="doi">
                    10.1016/j.canlet.2026.218786
                </ArticleId>
            </ArticleIdList>
            <ReferenceList>
                <Reference>
                    <ArticleIdList>
                        <ArticleId IdType="doi">
                            10.1093/neuonc/noaa118
                        </ArticleId>
                    </ArticleIdList>
                </Reference>
            </ReferenceList>
        </PubmedData>
    </PubmedArticle>
    """

    connector = PubMedConnector()
    result = connector._normalize_article(
        ET.fromstring(xml),
        "HER2",
    )

    assert result is not None
    assert result["doi"] == "10.1016/j.canlet.2026.218786"
    assert result["metadata"]["doi"] == "10.1016/j.canlet.2026.218786"
    assert (
        result["metadata"]["article_ids"]["doi"]
        == "10.1016/j.canlet.2026.218786"
    )
