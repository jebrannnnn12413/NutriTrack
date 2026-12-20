from database import models
from modules import csv_io


def test_export_has_header_and_rows(user_id):
    models.add_log_entry(user_id, "2026-12-01", models.get_food(user_id, "Paneer"), 100, "12:00")
    lines = csv_io.export_log_csv(user_id).splitlines()
    assert lines[0] == ",".join(csv_io.LOG_COLUMNS) and len(lines) == 2 and "Paneer" in lines[1]
    assert len(csv_io.export_foods_csv(user_id).splitlines()) == 40


def test_log_export_import_roundtrip_into_another_account(user_id, other_user_id):
    models.add_log_entry(user_id, "2026-12-01", models.get_food(user_id, "Paneer"), 150, "12:00")
    models.add_log_entry(user_id, "2026-12-02", models.get_food(user_id, "Banana"), 100, "09:30")
    rows, error = csv_io.parse_csv_text(csv_io.export_log_csv(user_id))
    assert error == ""
    added, errors = csv_io.import_log_rows(other_user_id, rows)
    assert added == 2 and errors == []
    copied = models.load_log(other_user_id)
    assert [e["food_name"] for e in copied] == ["Paneer", "Banana"] and copied[0]["calories"] == 444.0
    assert copied[0]["source"] == "manual"


def test_bad_log_rows_are_reported_not_imported(user_id):
    rows = [
        {
            "date": "01/12/2026",
            "food_name": "Rice",
            "quantity": "100",
            "calories": "130",
            "protein": "2",
            "carbs": "28",
            "fat": "0.3",
        },
        {
            "date": "2026-12-01",
            "food_name": "Rice",
            "quantity": "-5",
            "calories": "130",
            "protein": "2",
            "carbs": "28",
            "fat": "0.3",
        },
        {
            "date": "2026-12-01",
            "food_name": "Rice",
            "quantity": "100",
            "calories": "abc",
            "protein": "2",
            "carbs": "28",
            "fat": "0.3",
        },
        {
            "date": "2026-12-01",
            "time": "25:99",
            "food_name": "Rice",
            "quantity": "100",
            "calories": "1",
            "protein": "1",
            "carbs": "1",
            "fat": "1",
        },
        {
            "date": "2026-12-01",
            "food_name": "",
            "quantity": "100",
            "calories": "1",
            "protein": "1",
            "carbs": "1",
            "fat": "1",
        },
        {
            "date": "2026-12-01",
            "food_name": "White rice (cooked)",
            "quantity": "100",
            "calories": "130",
            "protein": "2",
            "carbs": "28",
            "fat": "0.3",
        },
    ]
    added, errors = csv_io.import_log_rows(user_id, rows)
    assert added == 1 and len(errors) == 5 and errors[0].startswith("Row 2:")
    assert models.load_log(user_id)[0]["category"] == "Grains & Breads"


def test_food_import_skips_duplicates_and_reports_errors(user_id):
    rows = [
        {
            "food_name": "Paneer",
            "category": "Dairy",
            "calories": "296",
            "protein": "18",
            "carbs": "3",
            "fat": "22",
        },
        {
            "food_name": "Tofu",
            "category": "Pulses",
            "calories": "144",
            "protein": "15.8",
            "carbs": "2.8",
            "fat": "8.7",
            "fibre": "2.3",
            "diet_type": "vegan",
        },
        {
            "food_name": "Bad",
            "category": "X",
            "calories": "9999",
            "protein": "1",
            "carbs": "1",
            "fat": "1",
        },
    ]
    added, skipped, errors = csv_io.import_foods_rows(user_id, rows)
    assert (added, skipped, len(errors)) == (1, 1, 1)
    tofu = models.get_food(user_id, "Tofu")
    assert tofu["diet_type"] == "vegan" and tofu["source"] == "imported" and tofu["fibre"] == 2.3


def test_parse_csv_handles_bom_and_empty_files():
    rows, error = csv_io.parse_csv_text("\ufefffood_name,category\nRice,Grains\n")
    assert error == "" and rows[0]["food_name"] == "Rice"
    assert csv_io.parse_csv_text("")[1] == "The file is empty."


def test_import_of_first_version_files(user_id, tmp_path):
    data = tmp_path / "legacy"
    data.mkdir()
    (data / "food_database.csv").write_text(
        "food_name,category,calories,protein,carbs,fat\nPaneer,Dairy & Eggs,310.0,18.3,3.4,22.8\nMy dal,Pulses,120,7,17,3\n",
        encoding="utf-8",
    )
    (data / "food_log.csv").write_text(
        "entry_id,date,food_name,quantity,calories,protein,carbs,fat\n1,2026-11-30,Rice,100,130,2.7,28,0.3\n2,not-a-date,Rice,100,130,2.7,28,0.3\n",
        encoding="utf-8",
    )
    (data / "settings.txt").write_text(
        "display_name=Jebran\ncalorie_goal=2300\nprotein_goal=120\n", encoding="utf-8"
    )
    assert csv_io.legacy_files_exist(str(data)) is True
    summary = csv_io.import_legacy_files(user_id, str(data))
    assert summary == {"foods_added": 1, "foods_updated": 1, "log_added": 1, "settings": True}
    assert (
        models.get_food(user_id, "Paneer")["calories"] == 310.0
        and models.get_food(user_id, "My dal") is not None
    )
    assert (
        models.load_log(user_id)[0]["source"] == "imported"
        and models.load_log(user_id)[0]["time"] == ""
    )
    settings = models.load_settings(user_id)
    assert (
        settings["display_name"] == "Jebran"
        and settings["calorie_goal"] == 2300
        and settings["protein_goal"] == 120
    )


def test_legacy_settings_with_a_single_number(tmp_path):
    path = tmp_path / "settings.txt"
    path.write_text("2300\n", encoding="utf-8")
    assert csv_io.read_legacy_settings(str(path)) == {"calorie_goal": 2300}
    assert csv_io.read_legacy_settings(str(tmp_path / "missing.txt")) == {}
    assert csv_io.legacy_files_exist(str(tmp_path / "nothing")) is False
