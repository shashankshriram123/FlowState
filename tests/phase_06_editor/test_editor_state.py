from map.editor import EditorState
from map.loader import parse_map


def test_editor_generate_and_serialize(tmp_path):
    path = tmp_path / "map.json"
    state = EditorState()
    state.generate(seed=3)
    state.save(path)
    state.clear()
    state.load(path)
    assert parse_map(state.map_data).roads
