from paperweave.metadata import parse_arxiv_atom


def test_parse_arxiv_atom_extracts_paper_metadata():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom"
          xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry>
        <id>http://arxiv.org/abs/2606.29834v1</id>
        <updated>2026-06-30T17:59:59Z</updated>
        <published>2026-06-30T17:59:59Z</published>
        <title>
          Robo-ValueRL: Reliable Value Estimation for Robot Learning
        </title>
        <summary>
          We study reliable value estimation
          for embodied robot learning.
        </summary>
        <author><name>Ada Lovelace</name></author>
        <author><name>Grace Hopper</name></author>
        <category term="cs.RO" />
        <category term="cs.AI" />
      </entry>
    </feed>
    """

    metadata = parse_arxiv_atom(xml)

    assert metadata.title == "Robo-ValueRL: Reliable Value Estimation for Robot Learning"
    assert metadata.authors == "Ada Lovelace, Grace Hopper"
    assert metadata.abstract == "We study reliable value estimation for embodied robot learning."
    assert metadata.published_at == "2026-06-30T17:59:59Z"
    assert metadata.categories == "cs.RO, cs.AI"
