import json

import pytest

from stix_shifter.stix_translation import stix_translation


DATA_SOURCE = {
    "type": "identity",
    "id": "identity--3532c56d-ea72-48be-a2ad-1a53f4c9c6d3",
    "name": "Splunk",
    "identity_class": "system"
}


def translate_objects(data, stix_2_1):
    event = {"_time": "2026-01-01T12:00:00.000+00:00", **data}
    result = stix_translation.StixTranslation().translate(
        'splunk', 'results', DATA_SOURCE, [event], {"stix_2.1": stix_2_1})
    assert 'error' not in result, result
    # Inspect emitted STIX, including the translator's serialized object IDs.
    result = json.loads(json.dumps(result))
    observed = next(obj for obj in result['objects'] if obj['type'] == 'observed-data')
    if stix_2_1:
        return {obj['id']: obj for obj in result['objects'] if obj['id'] in observed['object_refs']}
    return observed['objects']


@pytest.mark.parametrize('stix_2_1', [False, True])
def test_url_domain_query_and_selection(stix_2_1):
    result = stix_translation.StixTranslation().translate(
        'splunk', 'query', '{}', "[domain-name:value = 'web.example']",
        {"stix_2.1": stix_2_1})
    assert 'error' not in result, result
    query = result['queries'][0]
    comparison, selected = query.split(' | fields ')
    assert '(url_domain = "web.example")' in comparison
    assert '(query = "web.example")' in comparison
    assert 'url_domain' in selected.split(', ')


@pytest.mark.parametrize('stix_2_1', [False, True])
def test_url_domain_result(stix_2_1):
    objects = translate_objects({
        "url_domain": "web.example", "url": "https://web.example/index.html"
    }, stix_2_1)
    domains = [obj['value'] for obj in objects.values() if obj['type'] == 'domain-name']
    assert domains == ['web.example']
    urls = [obj['value'] for obj in objects.values() if obj['type'] == 'url']
    assert urls == ['https://web.example/index.html']
    assert not any(obj['type'] == 'network-traffic' for obj in objects.values())


@pytest.mark.parametrize('stix_2_1', [False, True])
def test_url_domain_does_not_replace_dns_domain(stix_2_1):
    objects = translate_objects({
        "url_domain": "web.example", "query": "dns.example"
    }, stix_2_1)
    domains = {obj['value'] for obj in objects.values() if obj['type'] == 'domain-name'}
    assert domains == {'web.example', 'dns.example'}
    traffic = next(obj for obj in objects.values() if obj['type'] == 'network-traffic')
    dns_ref = traffic['extensions']['dns-ext']['question']['name_ref']
    assert objects[dns_ref]['value'] == 'dns.example'
    assert objects[traffic['dst_ref']]['value'] == 'dns.example'


@pytest.mark.parametrize('stix_2_1', [False, True])
def test_url_without_domain_field_is_unchanged(stix_2_1):
    objects = translate_objects({"url": "https://web.example/index.html"}, stix_2_1)
    assert not any(obj['type'] == 'domain-name' for obj in objects.values())
    assert any(obj.get('value') == 'https://web.example/index.html' for obj in objects.values())
