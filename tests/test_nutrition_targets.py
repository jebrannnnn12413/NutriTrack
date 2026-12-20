from recommendations import nutrition_targets as nt


def test_bmr_uses_mifflin_st_jeor():
    assert nt.calculate_bmr("male", 80, 180, 30) == 1780
    assert nt.calculate_bmr("female", 60, 165, 25) == 1345.25


def test_other_sex_is_between_male_and_female():
    male = nt.calculate_bmr("male", 70, 170, 30)
    female = nt.calculate_bmr("female", 70, 170, 30)
    assert female < nt.calculate_bmr("other", 70, 170, 30) < male


def test_tdee_uses_the_activity_factor():
    assert nt.calculate_tdee(1780, "sedentary") == 1780 * 1.2
    assert round(nt.calculate_tdee(1780, "moderate")) == 2759


def test_suggested_targets_for_a_maintenance_goal():
    result, errors = nt.suggest_targets(30, "male", 180, 80, "moderate", "maintain")
    assert errors == [] and result["bmr"] == 1780 and result["tdee"] == 2759
    assert result["calorie_target"] == 2750
    assert result["protein_target"] == 96
    assert result["fat_target"] == 86
    assert result["carbs_target"] == 399
    energy = result["protein_target"] * 4 + result["carbs_target"] * 4 + result["fat_target"] * 9
    assert abs(energy - result["calorie_target"]) < 30


def test_goal_changes_calories():
    maintain = nt.suggest_targets(30, "male", 180, 80, "moderate", "maintain")[0]["calorie_target"]
    lose = nt.suggest_targets(30, "male", 180, 80, "moderate", "lose")[0]["calorie_target"]
    gain = nt.suggest_targets(30, "male", 180, 80, "moderate", "gain")[0]["calorie_target"]
    assert lose < maintain < gain


def test_calories_never_fall_below_the_floor():
    result, errors = nt.suggest_targets(60, "female", 150, 45, "sedentary", "lose")
    assert result["calorie_target"] == 1200 and len(result["notes"]) >= 1


def test_invalid_profiles_are_rejected():
    assert nt.suggest_targets(5, "male", 180, 80, "moderate", "maintain")[0] is None
    assert nt.suggest_targets(30, "male", 20, 80, "moderate", "maintain")[0] is None
    assert nt.suggest_targets(30, "male", 180, 800, "moderate", "maintain")[0] is None
    assert nt.suggest_targets(30, "robot", 180, 80, "moderate", "maintain")[0] is None
    assert nt.suggest_targets("abc", "male", 180, 80, "moderate", "maintain")[0] is None
    clean, errors = nt.validate_profile(30, "male", 180, 80, "moderate", "maintain", "vegetarian")
    assert errors == [] and clean["age"] == 30 and clean["diet_type"] == "vegetarian"
    assert nt.validate_profile(30, "male", 180, 80, "moderate", "maintain", "carnivore")[0] is None
