from helpers import element, text_of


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
