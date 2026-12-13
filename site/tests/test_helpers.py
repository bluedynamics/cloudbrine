from helpers import element, link_targets, publisher_name_hits, text_of, unicode_ranges


def test_element_returns_the_source_slice_with_entities_intact():
    html = '<div><p class="t">Fast &amp; &lt;small&gt;</p><p>other</p></div>'
    assert element(html, 'class="t"') == '<p class="t">Fast &amp; &lt;small&gt;</p>'


def test_element_handles_nested_same_tags():
    html = '<div id="a"><div>inner</div> tail</div><div>next</div>'
    assert element(html, 'id="a"') == '<div id="a"><div>inner</div> tail</div>'


def test_text_of_decodes_and_joins_with_single_spaces():
    html = '<p class="t">Fast &amp;\n  <b>go</b>  <i>now</i></p>'
    assert text_of(html, 'class="t"') == "Fast & go now"


def test_void_element_without_slash_returns_only_that_tag():
    html = '<p><img data-x="1"><span>more</span></p>'
    assert element(html, 'data-x="1"') == '<img data-x="1">'
    assert text_of(html, 'data-x="1"') == ""


def test_self_closed_element_returns_only_that_tag():
    html = '<p><br data-x="1"/><span>more</span></p>'
    assert element(html, 'data-x="1"') == '<br data-x="1"/>'


def test_unicode_ranges_reads_single_points_spans_and_wildcards():
    assert unicode_ranges("U+1F1E6-1F1FF, U+1F3F4,u+4??") == [
        (0x1F1E6, 0x1F1FF),
        (0x1F3F4, 0x1F3F4),
        (0x400, 0x4FF),
    ]


def test_publisher_name_is_found_in_any_spelling_outside_repository_addresses():
    for text in [
        "by BlueDynamics",
        "by Bluedynamics",
        "by Blue Dynamics",
        "by BLUE-DYNAMICS",
        "see bluedynamics.github.io/x",
        "see https://github.com/BlueDynamics/x",
    ]:
        assert publisher_name_hits(text), text


def test_publisher_name_is_allowed_inside_repository_addresses():
    text = (
        "git clone https://github.com/bluedynamics/cloudbrine.git "
        "and ghcr.io/bluedynamics/zodb-pgjsonb-thumborblobloader:latest "
        "or github.com/bluedynamics"
    )
    assert publisher_name_hits(text) == []


def test_link_targets_collects_href_and_src_and_ids():
    html = (
        '<a href="../a/#x" id="top">a</a><img src="_static/i.png">'
        '<link rel="stylesheet" href="s.css?v=1"><a name="old"></a><span id="y"></span>'
    )
    urls, ids = link_targets(html)
    assert urls == ["../a/#x", "_static/i.png", "s.css?v=1"]
    assert ids == {"top", "old", "y"}
