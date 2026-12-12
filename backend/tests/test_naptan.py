# AI-assisted: Claude Sonnet 4.6, 2026-04-20
"""
Tests for the NaPTAN streaming XML parser.

The production file is 17 MB, so we exercise the parser with a small inline
fixture that covers the features actually used in the app:

  - multiple <StopPoint> records, one in-region and one out-of-region,
  - the REGION_BBOX filter that trims the 17 MB download to the Lancaster
    corridor,
  - the rail-specific TIPLOC / CRS annotation when the XML carries an
    AnnotatedRailRef element,
  - stripping of whitespace / empty text inside nested Place and Translation
    wrappers (the exact shape that tripped us up in the initial parser cut).
"""
from __future__ import annotations

import textwrap

from live_data.parsers.naptan import parse_naptan_xml


# Regional coordinates fall inside REGION_BBOX = 53.65..54.15, -3.10..-2.55.
# Out-of-region coordinates are well outside (Manchester).
_REGIONAL_LAT = "54.0478"
_REGIONAL_LON = "-2.8055"
_OUTSIDE_LAT = "53.4808"
_OUTSIDE_LON = "-2.2426"


def _xml(stops_xml: str) -> bytes:
    return textwrap.dedent(f"""\
        <?xml version="1.0" encoding="UTF-8"?>
        <NaPTAN xmlns="http://www.naptan.org.uk/">
          <StopPoints>
            {stops_xml}
          </StopPoints>
        </NaPTAN>
    """).encode("utf-8")


def test_in_region_stop_is_kept_with_coordinates():
    xml = _xml(f"""
        <StopPoint>
          <AtcoCode>1100DEB00001</AtcoCode>
          <Descriptor>
            <CommonName>Lancaster Bus Station</CommonName>
            <Street>Damside Street</Street>
          </Descriptor>
          <Place>
            <NptgLocalityRef>E0057754</NptgLocalityRef>
            <Location>
              <Translation>
                <Longitude>{_REGIONAL_LON}</Longitude>
                <Latitude>{_REGIONAL_LAT}</Latitude>
              </Translation>
            </Location>
          </Place>
          <StopClassification>
            <StopType>BCT</StopType>
          </StopClassification>
          <AdministrativeAreaRef>110</AdministrativeAreaRef>
        </StopPoint>
    """)

    stops = parse_naptan_xml(xml)

    assert "1100DEB00001" in stops
    entry = stops["1100DEB00001"]
    assert entry["common_name"] == "Lancaster Bus Station"
    assert entry["stop_type"] == "BCT"
    assert entry["latitude"] == float(_REGIONAL_LAT)
    assert entry["longitude"] == float(_REGIONAL_LON)


def test_out_of_region_stop_is_discarded_by_default():
    xml = _xml(f"""
        <StopPoint>
          <AtcoCode>1800MAN00001</AtcoCode>
          <Descriptor>
            <CommonName>Manchester Piccadilly</CommonName>
          </Descriptor>
          <Place>
            <Location>
              <Translation>
                <Longitude>{_OUTSIDE_LON}</Longitude>
                <Latitude>{_OUTSIDE_LAT}</Latitude>
              </Translation>
            </Location>
          </Place>
          <StopClassification>
            <StopType>BCT</StopType>
          </StopClassification>
        </StopPoint>
    """)

    stops = parse_naptan_xml(xml)

    assert stops == {}


def test_region_filter_can_be_disabled():
    # Lets diagnostic tooling see raw stop counts without the production
    # bbox restriction.
    xml = _xml(f"""
        <StopPoint>
          <AtcoCode>1800MAN00001</AtcoCode>
          <Descriptor>
            <CommonName>Manchester Piccadilly</CommonName>
          </Descriptor>
          <Place>
            <Location>
              <Translation>
                <Longitude>{_OUTSIDE_LON}</Longitude>
                <Latitude>{_OUTSIDE_LAT}</Latitude>
              </Translation>
            </Location>
          </Place>
        </StopPoint>
    """)

    stops = parse_naptan_xml(xml, filter_region=False)

    assert "1800MAN00001" in stops


def test_rail_annotations_are_extracted():
    xml = _xml(f"""
        <StopPoint>
          <AtcoCode>9100LANCSTR</AtcoCode>
          <Descriptor>
            <CommonName>Lancaster Rail Station</CommonName>
          </Descriptor>
          <Place>
            <Location>
              <Translation>
                <Longitude>{_REGIONAL_LON}</Longitude>
                <Latitude>{_REGIONAL_LAT}</Latitude>
              </Translation>
            </Location>
          </Place>
          <StopClassification>
            <StopType>RLY</StopType>
            <AnnotatedRailRef>
              <TiplocRef>LANCSTR</TiplocRef>
              <CrsRef>LAN</CrsRef>
            </AnnotatedRailRef>
          </StopClassification>
        </StopPoint>
    """)

    stops = parse_naptan_xml(xml)

    assert stops["9100LANCSTR"]["tiploc"] == "LANCSTR"
    assert stops["9100LANCSTR"]["crs"] == "LAN"


def test_batch_filters_mixed_stops():
    # One regional + one out-of-region in a single document — only the
    # regional one survives the filter.
    xml = _xml(f"""
        <StopPoint>
          <AtcoCode>1100DEB00002</AtcoCode>
          <Descriptor><CommonName>Lancaster Castle</CommonName></Descriptor>
          <Place>
            <Location>
              <Translation>
                <Longitude>{_REGIONAL_LON}</Longitude>
                <Latitude>{_REGIONAL_LAT}</Latitude>
              </Translation>
            </Location>
          </Place>
        </StopPoint>
        <StopPoint>
          <AtcoCode>1800MAN00002</AtcoCode>
          <Descriptor><CommonName>Manchester Victoria</CommonName></Descriptor>
          <Place>
            <Location>
              <Translation>
                <Longitude>{_OUTSIDE_LON}</Longitude>
                <Latitude>{_OUTSIDE_LAT}</Latitude>
              </Translation>
            </Location>
          </Place>
        </StopPoint>
    """)

    stops = parse_naptan_xml(xml)

    assert list(stops.keys()) == ["1100DEB00002"]


def test_stop_without_atcocode_is_skipped():
    # AtcoCode is the dict key; a record missing it cannot be addressed so
    # it must be discarded rather than indexed under an empty string.
    xml = _xml(f"""
        <StopPoint>
          <Descriptor><CommonName>Anonymous</CommonName></Descriptor>
          <Place>
            <Location>
              <Translation>
                <Longitude>{_REGIONAL_LON}</Longitude>
                <Latitude>{_REGIONAL_LAT}</Latitude>
              </Translation>
            </Location>
          </Place>
        </StopPoint>
    """)

    assert parse_naptan_xml(xml) == {}
