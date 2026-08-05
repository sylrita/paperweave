from paperweave.db import connect, init_db
from paperweave.relation_candidates import select_relation_candidates
from paperweave.repositories import (
    NoteRepository,
    PaperRepository,
    RelationRepository,
    SnapshotRepository,
)


def test_select_relation_candidates_ranks_robot_vla_papers_above_unrelated(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import(
            "2606.10001",
            "Vision Language Action Policy for Robot Manipulation",
            None,
            "https://arxiv.org/abs/2606.10001",
            "https://arxiv.org/pdf/2606.10001",
            abstract="A VLA robot manipulation method for generalization.",
            categories="cs.RO cs.AI",
        )
        related = papers.create_or_update_from_import(
            "2606.10002",
            "Robot VLA Generalization with Attentive Policies",
            None,
            "https://arxiv.org/abs/2606.10002",
            "https://arxiv.org/pdf/2606.10002",
            abstract="A robot manipulation paper about VLA generalization.",
            categories="cs.RO cs.AI",
        )
        unrelated = papers.create_or_update_from_import(
            "2606.10003",
            "Protein Folding With Sequence Models",
            None,
            "https://arxiv.org/abs/2606.10003",
            "https://arxiv.org/pdf/2606.10003",
            abstract="Biology sequence prediction.",
            categories="q-bio.BM",
        )
        SnapshotRepository(connection).create(
            source.id,
            "papers.cool/Kimi",
            None,
            None,
            "hash-source",
            "https://papers.cool/arxiv/2606.10001",
            "captured",
            None,
            "collector",
        )

        candidates = select_relation_candidates(connection, source.id, test_settings.data_root, top_k=2)

        assert [candidate.paper_id for candidate in candidates] == [related.id, unrelated.id]
        assert candidates[0].score > candidates[1].score
        assert "title" in candidates[0].reasons


def test_select_relation_candidates_uses_latest_kimi_and_lower_weight_notes(test_settings):
    def add_kimi_snapshot(connection, paper_id, name, markdown):
        relative_path = f"papers/{paper_id}/{name}.md"
        path = test_settings.data_root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(markdown, encoding="utf-8")
        SnapshotRepository(connection).create(
            paper_id,
            "papers.cool/Kimi",
            None,
            relative_path,
            name,
            f"https://papers.cool/arxiv/{paper_id}",
            "captured",
            None,
            "collector",
        )

    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2606.10101", None, None, None, None)
        kimi_match = papers.create_or_update_from_import("2606.10102", None, None, None, None)
        notes_match = papers.create_or_update_from_import("2606.10103", None, None, None, None)

        add_kimi_snapshot(connection, source.id, "source", "latent robot memory planning")
        add_kimi_snapshot(connection, kimi_match.id, "related", "latent robot memory planning")
        add_kimi_snapshot(connection, notes_match.id, "old", "latent robot memory planning")
        add_kimi_snapshot(connection, notes_match.id, "latest", "protein sequence structure")
        NoteRepository(connection).create(source.id, "private benchmark clue", "idea", None)
        NoteRepository(connection).create(notes_match.id, "private benchmark clue", "idea", None)

        candidates = select_relation_candidates(
            connection, source.id, test_settings.data_root, top_k=2
        )

        assert [candidate.paper_id for candidate in candidates] == [
            kimi_match.id,
            notes_match.id,
        ]
        assert candidates[0].score > candidates[1].score
        assert candidates[0].reasons == ["interpretation"]
        assert candidates[1].reasons == ["notes"]


def test_select_relation_candidates_excludes_empty_incomplete_papers(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import(
            "2606.10201", "Robot Memory", None, None, None
        )
        metadata_candidate = papers.create_or_update_from_import(
            "2606.10202", "Robot Memory Planning", None, None, None
        )
        captured_candidate = papers.create_or_update_from_import(
            "2606.10203", None, None, None, None
        )
        empty_incomplete = papers.create_or_update_from_import(
            "2606.10204", None, None, None, None
        )
        papers.update_import_status(captured_candidate.id, "captured")

        candidates = select_relation_candidates(
            connection, source.id, test_settings.data_root, top_k=10
        )

        assert [candidate.paper_id for candidate in candidates] == [
            metadata_candidate.id,
            captured_candidate.id,
        ]
        assert empty_incomplete.id not in {
            candidate.paper_id for candidate in candidates
        }


def test_select_relation_candidates_uses_structured_digest_sections(test_settings):
    def add_snapshot(connection, paper_id, markdown):
        relative_path = f"papers/{paper_id}/structured.md"
        path = test_settings.data_root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(markdown, encoding="utf-8")
        SnapshotRepository(connection).create(
            paper_id,
            "papers.cool/Kimi",
            None,
            relative_path,
            f"hash-{paper_id}",
            f"https://papers.cool/arxiv/{paper_id}",
            "captured",
            None,
            "collector",
        )

    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2606.32001", "Source", None, None, None)
        q3_match = papers.create_or_update_from_import("2606.32002", "Method Match", None, None, None)
        noisy_match = papers.create_or_update_from_import("2606.32003", "Noisy Match", None, None, None)
        distracting_prefix = " ".join(f"noise{index}" for index in range(800))
        add_snapshot(
            connection,
            source.id,
            f"{distracting_prefix}\n## Q3 Solution\nattention before action robot policy",
        )
        add_snapshot(
            connection,
            q3_match.id,
            "## Q3 Solution\nattention before action robot policy",
        )
        add_snapshot(
            connection,
            noisy_match.id,
            f"{distracting_prefix}\n## Q3 Solution\nprotein sequence folding",
        )

        candidates = select_relation_candidates(connection, source.id, test_settings.data_root, top_k=2)

        assert candidates[0].paper_id == q3_match.id
        assert "interpretation" in candidates[0].reasons


def test_select_relation_candidates_boosts_existing_graph_neighbors(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import("2606.32101", "VLA Policy", None, None, None, abstract="attention robot policy")
        anchor = papers.create_or_update_from_import("2606.32102", "VLA Anchor", None, None, None, abstract="attention robot policy")
        graph_neighbor = papers.create_or_update_from_import("2606.32103", "Graph Neighbor", None, None, None, abstract="weak overlap")
        baseline = papers.create_or_update_from_import("2606.32104", "Baseline", None, None, None, abstract="weak overlap")
        RelationRepository(connection).upsert_ai_relation(
            anchor.id,
            graph_neighbor.id,
            "RELATED_TO",
            "Existing strong relation.",
            None,
            0.95,
            0.9,
            "gpt-test",
        )

        candidates = select_relation_candidates(connection, source.id, test_settings.data_root, top_k=3)

        assert [candidate.paper_id for candidate in candidates][:2] == [anchor.id, graph_neighbor.id]
        assert "graph" in candidates[1].reasons
        assert baseline.id not in [candidate.paper_id for candidate in candidates[:2]]


def test_select_relation_candidates_excludes_active_direct_relations(test_settings):
    with connect(test_settings.database_path) as connection:
        init_db(connection)
        papers = PaperRepository(connection)
        source = papers.create_or_update_from_import(
            "2606.32201", "Source", None, None, None, abstract="attention robot policy"
        )
        existing = papers.create_or_update_from_import(
            "2606.32202", "Existing", None, None, None, abstract="attention robot policy"
        )
        alternative = papers.create_or_update_from_import(
            "2606.32203", "Alternative", None, None, None, abstract="attention robot"
        )
        RelationRepository(connection).upsert_ai_relation(
            source.id,
            existing.id,
            "RELATED_TO",
            "Already analyzed.",
            None,
            0.95,
            0.9,
            "gpt-test",
        )

        candidates = select_relation_candidates(
            connection, source.id, test_settings.data_root, top_k=3
        )

        assert existing.id not in [candidate.paper_id for candidate in candidates]
        assert candidates[0].paper_id == alternative.id
