from app import colors


def test_teachers_get_well_separated_hues(tmp_path):
    path = tmp_path / "colors.yaml"
    hues = colors.assign({"teachers": [f"Teacher {i}" for i in range(6)]}, path)["teachers"]
    values = list(hues.values())
    gaps = [colors._distance(a, b) for i, a in enumerate(values) for b in values[i + 1:]]
    # Names are added one at a time, so 6 names end up at least 45° apart.
    assert min(gaps) >= 45


def test_studios_and_teachers_are_separate_groups(tmp_path):
    path = tmp_path / "colors.yaml"
    hues = colors.assign({"studios": ["Kind Yoga"], "teachers": ["Cécé"]}, path)
    # Each group starts with the full wheel, so the first of each may share a color.
    assert hues["studios"]["Kind Yoga"] == hues["teachers"]["Cécé"]


def test_colors_are_kept_between_runs(tmp_path):
    path = tmp_path / "colors.yaml"
    first = colors.assign({"teachers": ["Ana", "Bea"]}, path)["teachers"]
    second = colors.assign({"teachers": ["Bea", "New", "Ana"]}, path)["teachers"]
    assert second["Ana"] == first["Ana"]
    assert second["Bea"] == first["Bea"]
    assert "New" in second


def test_hand_edited_color_is_respected(tmp_path):
    path = tmp_path / "colors.yaml"
    path.write_text("studios:\n  Kind Yoga: 120\n", encoding="utf-8")
    assert colors.assign({"studios": ["Kind Yoga"]}, path)["studios"]["Kind Yoga"] == 120
