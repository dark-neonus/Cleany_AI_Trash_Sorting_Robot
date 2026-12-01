from models import newest

REPOS = [
    "cleany-ai/setupv2_yolo_20271020_2008",
    "cleany-ai/setupv3_yolo_20261129_2318",
    "cleany-ai/setupv3_yolo_20261201_0900",
    "cleany-ai/setupv3_act_pick_20261202_0100",
    "cleany-ai/setupv3_act_dino_pick_20261130_0210",
    "cleany-ai/yolo_kaggle_garbage_20261016_2356",
]


def test_newest_of_the_current_setup():
    assert newest(REPOS, "yolo", "setupv3") == "cleany-ai/setupv3_yolo_20261201_0900"
    # by timestamp, not by name: act_pick is newer than act_dino_pick
    assert newest(REPOS, "pick", "setupv3") == "cleany-ai/setupv3_act_pick_20261202_0100"


def test_no_model_of_a_setup():
    assert newest(REPOS, "pick", "setupv4") is None


def test_v2_models_are_a_family_of_their_own():
    repos = [*REPOS, "cleany-ai/setupv3_yolo_v2_20261203_1000", "cleany-ai/setupv3_act_dino_pick_v2_20261204_0300"]
    assert newest(repos, "yolo_v2", "setupv3") == "cleany-ai/setupv3_yolo_v2_20261203_1000"
    assert newest(repos, "pick_v2", "setupv3") == "cleany-ai/setupv3_act_dino_pick_v2_20261204_0300"
    # and the v1 `latest` never picks a v2 model, however new
    assert newest(repos, "yolo", "setupv3") == "cleany-ai/setupv3_yolo_20261201_0900"
    assert newest(repos, "pick", "setupv3") == "cleany-ai/setupv3_act_pick_20261202_0100"
