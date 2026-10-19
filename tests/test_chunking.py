from rag_app.chunking import MAX_CHARS, chunk_paragraphs, clean, is_footer, merge_page_breaks


def test_clean_removes_markdown_and_spaced_titles():
    assert clean("_ARTICLE 6_ .    Le Président") == "ARTICLE 6 . Le Président"
    assert clean("### P R É A M B U L E") == "PRÉAMBULE"


def test_footers_are_detected():
    assert is_footer("8 mars 2024") and is_footer("17")
    assert not is_footer("ARTICLE 17. Le Président")


def test_paragraph_cut_by_page_break_is_merged():
    merged = merge_page_breaks([(16, "un député ne peut être"), (17, "signataire de plus de trois motions."), (17, "Le Premier ministre peut…")])
    assert merged == [(16, "un député ne peut être signataire de plus de trois motions."), (17, "Le Premier ministre peut…")]


def test_structure_title_article_and_numbered_alineas():
    chunks = chunk_paragraphs([
        (16, "Titre V"), (16, "DES RAPPORTS ENTRE LE PARLEMENT ET LE GOUVERNEMENT"),
        (16, "ARTICLE 49. Le Premier ministre engage…"), (16, "L'Assemblée nationale met en cause…"),
        (17, "Le Premier ministre peut, après délibération…"),
        (17, "ARTICLE 50. Lorsque l'Assemblée nationale adopte une motion de censure…"),
    ])
    art49 = chunks[0]
    assert all(isinstance(v, (str, int)) for v in art49.metadata.values())  # Chroma et S3 Vectors : métadonnées simples
    assert art49.metadata["article"] == "49" and art49.metadata["pages"] == "16-17" and art49.metadata["alineas"] == "1-3"
    assert art49.page_content.startswith("Constitution de 1958 — Titre V : Des rapports entre le parlement et le gouvernement — ARTICLE 49")
    assert "[alinéa 3] Le Premier ministre peut" in art49.page_content
    assert chunks[1].metadata["article"] == "50"


def test_article_premier_and_annex_texts():
    chunks = chunk_paragraphs([
        (1, "ARTICLE PREMIER. La France est une République indivisible."),
        (34, "CHARTE DE L'ENVIRONNEMENT DE 2004"), (34, "ARTICLE 1er. Chacun a le droit de vivre…"),
    ])
    assert [(c.metadata["texte"], c.metadata["article"]) for c in chunks] == [
        ("Constitution de 1958", "1"), ("Charte de l'environnement de 2004", "1")]


def test_long_article_is_split_between_alineas_with_repeated_header():
    long_alinea = "x" * (MAX_CHARS // 2 + 10)
    chunks = chunk_paragraphs([(10, "ARTICLE 34. La loi fixe les règles :")] + [(10, long_alinea)] * 3)
    assert len(chunks) >= 2
    assert all(c.page_content.startswith("Constitution de 1958 — ARTICLE 34") for c in chunks)
    assert "(suite)" in chunks[1].page_content.splitlines()[0]
    assert chunks[1].metadata["alineas"].startswith(str(int(chunks[0].metadata["alineas"].split("-")[-1]) + 1))
