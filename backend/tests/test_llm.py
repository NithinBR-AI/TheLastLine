from app.engine.llm import clean, speakable


def test_clean_removes_reasoning_block():
    assert clean("<think>plan</think>\nI was there.") == "I was there."


def test_speakable_strips_asterisks_and_line_breaks():
    assert speakable("Who is *they*?\n\nI was there.  ") == "Who is they? I was there."


def test_speakable_leaves_plain_text_alone():
    assert speakable("Then don't.") == "Then don't."
