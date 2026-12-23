from __future__ import unicode_literals, division, absolute_import, print_function

__license__   = 'GPL v3'
__copyright__ = '2011, Grant Drake'

import os
import posixpath
from calibre.ebooks.oeb.base import OEB_DOCS
from calibre.ebooks.oeb.transforms.jacket import render_jacket

def add_replace_jacket(container, log, mi, output_profile, jacket_end_book):
    log('\tAdding or updating jacket')
    jacket_data = render_jacket(mi, output_profile)

    existing_jacket = find_current_jacket(container)
    if existing_jacket is not None:
        log('\t Current jacket replaced: ', existing_jacket)
        container.set(existing_jacket, jacket_data)
        return True

    remove_non_legacy_jacket(container, log)

    # Make sure the id and href for this jacket do not conflict with any
    # unrelated existing files.

    id, href = container.generate_unique('calibre_jacket', 'jacket.xhtml')
    opf_path = os.path.dirname(container.name_path_map[container.opf_name])

    # That href will have been generated assuming same directory as opf
    path = os.path.join(opf_path, href)
    name = href

    # Put the data in our container data cache to ensure included when ePub rebuilt
    container.name_path_map[name] = path
    container.set(name, jacket_data)

    # Now we need to add to the manifest
    container.add_to_manifest(id, href)

    # Match EPUB Polish: insert first, or after the cover if it is first.
    insert_pos = 0
    spine_items = list(container.get_spine_items())
    if spine_items:
        first_spine_name = container.href_to_name(spine_items[0].get('href'))
        if first_spine_name == find_cover_page(container):
            insert_pos = 1

    if jacket_end_book:
        insert_pos = -1
    container.add_to_spine(id, index=insert_pos)
    container.set(container.opf_name, container.opf)
    return True

def find_cover_page(container):
    version = container.opf.get('version', '2.0')
    if int(version.split('.')[0]) < 3:
        return find_guide_cover_page(container)

    manifest_items = container.opf_xpath(
        '//opf:manifest/opf:item[@href and @properties]')
    for item in manifest_items:
        if 'calibre:title-page' in item.get('properties').split():
            return container.href_to_name(item.get('href'))

    for item in manifest_items:
        if 'nav' not in item.get('properties').split():
            continue
        nav_name = container.href_to_name(item.get('href'))
        nav = container.get_parsed_etree(nav_name)
        cover_hrefs = nav.xpath(
            '//x:nav[@epub:type="landmarks"]//x:a[@epub:type="cover"]/@href',
            namespaces={
                'x': 'http://www.w3.org/1999/xhtml',
                'epub': 'http://www.idpf.org/2007/ops',
            },
        )
        for href in cover_hrefs:
            name = container.href_to_name(
                href.partition('#')[0], base=posixpath.dirname(nav_name))
            if container.mime_map.get(name, '').lower() in OEB_DOCS:
                return name

    return find_guide_cover_page(container)

def find_guide_cover_page(container):
    for reference in container.opf_xpath(
            '//opf:guide/opf:reference[@href and @type]'):
        if reference.get('type').lower() == 'cover':
            name = container.href_to_name(reference.get('href'))
            if container.mime_map.get(name, '').lower() in OEB_DOCS:
                return name

def find_current_jacket(container):
    for item in container.get_spine_items():
        if item.get('media-type') not in ('application/xhtml+xml', 'text/html'):
            continue
        href = item.get('href')
        if href:
            name = container.href_to_name(href)
            if is_current_jacket(container.get_parsed_etree(name)):
                return name
    return None

def remove_non_legacy_jacket(container, log):
    for name in list(container.name_path_map.keys()):
        if 'jacket' in name and name.endswith('.xhtml'):
            data = container.get_parsed_etree(name)
            if is_current_jacket(data):
                log('\t Current jacket removed: ', name)
                container.delete_from_manifest(name)
                return

def remove_legacy_jackets(container, log):
    log('\tLooking for legacy jackets')
    dirtied = False
    for name in list(container.name_path_map.keys()):
        if 'jacket' in name and name.endswith('.xhtml'):
            data = container.get_parsed_etree(name)
            if not is_current_jacket(data) and is_legacy_jacket(data):
                log('\t Legacy jacket found: ', name)
                dirtied = True
                container.delete_from_manifest(name)
    return dirtied

def remove_all_jackets(container, log):
    log('\tLooking for all jackets')
    dirtied = False
    for name in list(container.name_path_map.keys()):
        if 'jacket' in name and name.endswith('.xhtml'):
            data = container.get_parsed_etree(name)
            if is_current_jacket(data) or is_legacy_jacket(data):
                log('\t Jacket removed: ', name)
                dirtied = True
                container.delete_from_manifest(name)
    return dirtied

def is_legacy_jacket(html):
    nodes = html.xpath('//x:h1[starts-with(@class,"calibrerescale")]',
            namespaces={'x':'http://www.w3.org/1999/xhtml'})
    if not nodes:
        nodes = html.xpath('//x:h2[starts-with(@class,"calibrerescale")]',
            namespaces={'x':'http://www.w3.org/1999/xhtml'})
    return len(nodes) > 0

def is_current_jacket(html):
    nodes = html.xpath('//x:meta[@name="calibre-content" and @content="jacket"]',
            namespaces={'x':'http://www.w3.org/1999/xhtml'})
    return len(nodes) > 0
