from amiugo.detect import CentroidTracker, Detection


def test_fast_bag_keeps_one_track_id():
    tracker = CentroidTracker()
    ids = []
    for x in (0.15, 0.28, 0.45, 0.62, 0.80):
        visible = tracker.update([Detection(x=x, y=0.4)])
        ids.append(visible[0][0])
    assert ids == ["T1", "T1", "T1", "T1", "T1"]


def test_two_bags_keep_separate_ids():
    tracker = CentroidTracker()
    first = tracker.update([Detection(0.2, 0.3), Detection(0.2, 0.7)])
    second = tracker.update([Detection(0.35, 0.3), Detection(0.35, 0.7)])
    assert [item[0] for item in first] == ["T1", "T2"]
    assert [item[0] for item in second] == ["T1", "T2"]
