from Scripts.check_no_new_generated_artifacts import added_generated_files


def test_new_generated_artifacts_are_rejected() -> None:
    output = "A\tartifacts/new-pack.json\nA\tevidence/new-proof.txt\nM\tScripts/tool.py\n"

    assert added_generated_files(output) == [
        "artifacts/new-pack.json",
        "evidence/new-proof.txt",
    ]


def test_legacy_modifications_and_source_files_are_allowed() -> None:
    output = "M\tartifacts/legacy.json\nA\ttests/fixtures/example.json\n"

    assert added_generated_files(output) == []