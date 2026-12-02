"""Fetch and parse BOM warning product IDQ21035."""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
from ftplib import FTP
from io import BytesIO
import logging
import xml.etree.ElementTree as ET

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

_LOGGER = logging.getLogger(__name__)
FTP_HOST = "ftp.bom.gov.au"
FTP_DIRECTORY = "/anon/gen/fwo"
PRODUCT_FILENAME = "IDQ21035.xml"
PRODUCT_ID = "IDQ21035"
UPDATE_INTERVAL = timedelta(minutes=5)
FTP_TIMEOUT = 25

WARNING_TYPES = {
    "STW": "severe_thunderstorm_warning",
    "SEV": "severe_weather_warning",
    "FLW": "flood_warning",
    "FLA": "flood_watch",
    "MW": "marine_wind_warning",
    "HSW": "hazardous_surf_warning",
    "HW": "heatwave_warning",
    "TCW": "tropical_cyclone_warning",
    "FWW": "fire_weather_warning",
    "FRO": "frost_warning",
}
MAJOR_TYPES = {"STW", "SEV", "FLW", "FLA", "TCW", "FWW"}
PHASES = {
    "NEW": "new", "UPD": "update", "REN": "renewal",
    "CAN": "cancelled", "END": "final", "UPG": "upgrade", "DWN": "downgrade",
}


def _text(element: ET.Element | None) -> str | None:
    if element is None:
        return None
    value = " ".join(" ".join(element.itertext()).split())
    return value or None


def _text_by_type(parent: ET.Element | None, type_name: str) -> str | None:
    if parent is None:
        return None
    for element in parent.findall(".//text"):
        if element.get("type") == type_name:
            return _text(element)
    return None


def parse_warning_xml(xml_bytes: bytes) -> dict:
    """Convert the BOM XML product into BoM-style warning objects."""
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as err:
        raise ValueError(f"Invalid XML in {PRODUCT_FILENAME}: {err}") from err

    amoc = root.find("amoc")
    warning_info = root.find(".//warning-info")
    product_issue = _text(amoc.find("issue-time-utc")) if amoc is not None else None
    product_expiry = _text(amoc.find("expiry-time")) if amoc is not None else None
    product_phase = _text(amoc.find("phase")) if amoc is not None else None
    product_status = _text(amoc.find("status")) if amoc is not None else None

    title = _text_by_type(warning_info, "warning_title")
    short_title = title.split(" - ", 1)[0] if title else "BOM Warning"
    area_summary = _text_by_type(warning_info, "warning_area_summary")
    phenomena = _text_by_type(warning_info, "warning_phenomena_summary")
    advice = _text_by_type(warning_info, "warning_advice")
    next_issue = _text_by_type(warning_info, "warning_next_issue")

    warnings: list[dict] = []

    for hazard_index, hazard in enumerate(root.findall(".//hazard"), start=1):
        hazard_type = (hazard.get("type") or "UNKNOWN").upper()
        phase_code = (hazard.get("phase") or product_phase or "").upper()
        phase = PHASES.get(phase_code, phase_code.lower() or "unknown")
        warning_type = WARNING_TYPES.get(hazard_type, "unknown")
        group = "major" if hazard_type in MAJOR_TYPES else "minor"
        expiry = hazard.get("end-time-local") or product_expiry
        hazard_start = hazard.get("start-time-local") or product_issue

        areas = hazard.findall("./area-list/area")
        if not areas and hazard.get("parent-aac"):
            areas = [ET.Element("area", {
                "aac": hazard.get("parent-aac", ""),
                "description": hazard.get("parent-aac", ""),
            })]

        for area in areas:
            area_id = (area.get("aac") or "").strip()
            area_name = (area.get("description") or area_id).strip()

            forecast_parts = []
            for period in area.findall(".//forecast-period"):
                forecast_text = _text_by_type(period, "forecast")
                if forecast_text:
                    forecast_parts.append(forecast_text)

            warnings.append({
                "id": f"{area_id}_{PRODUCT_ID}",
                "area_id": area_id or None,
                "type": warning_type,
                "title": title or warning_type.replace("_", " ").title(),
                "short_title": short_title,
                "state": area_id[:3] if len(area_id) >= 3 else "QLD",
                "warning_group_type": group,
                "issue_time": product_issue or hazard_start,
                "expiry_time": expiry,
                "phase": phase,
                "product_id": PRODUCT_ID,
                "hazard_type": hazard_type,
                "hazard_severity": hazard.get("severity"),
                "hazard_start_time": hazard_start,
                "area_name": area_name,
                "area_summary": area_summary,
                "phenomena": phenomena,
                "advice": advice,
                "instructions": advice,
                "description": " ".join(forecast_parts) or area_summary,
                "forecast": forecast_parts,
            })

    active_warnings = [
        item for item in warnings
        if item["phase"] != "cancelled"
    ]   

    active_count = 1 if active_warnings else 0

    # Build a dictionary of currently affected areas using unique area IDs.
    affected_areas = {
        item["area_id"]: item["area_name"]
        for item in active_warnings
        if item["area_id"]
    }

    affected_area_list = [
        {"area_id": area_id, "name": name}
        for area_id, name in sorted(affected_areas.items())
    ]

    zone_count = len(affected_areas)

    return {
        "count": active_count,
        "zone_count": zone_count,
        "warnings": warnings,
        "metadata": {
            "product_id": PRODUCT_ID,
            "product_title": title,
            "area_summary": area_summary,
            "phenomena_summary": phenomena,
            "advice": advice,
            "next_issue": next_issue,
            "issue_time": product_issue,
            "expiry_time": product_expiry,
            "product_phase": product_phase,
            "product_status": product_status,
            "affected_areas": affected_area_list,
            "added_areas": [],
            "removed_areas": [],
            "last_updated": datetime.now(timezone.utc).isoformat(),
            "attribution": "Data provided by the Australian Bureau of Meteorology",
            "source": f"ftp://{FTP_HOST}{FTP_DIRECTORY}/{PRODUCT_FILENAME}",
        },
    }

def _download_and_parse() -> dict:
    """Download the XML to memory and parse it; no file is written."""
    buffer = BytesIO()
    ftp = FTP(timeout=FTP_TIMEOUT)

    try:
        ftp.connect(FTP_HOST, 21)
        ftp.login()
        ftp.cwd(FTP_DIRECTORY)

        # Check whether BOM has published this warning product.
        files = ftp.nlst(PRODUCT_FILENAME)

        if not files:
            _LOGGER.info(
                "%s is not currently published by BOM; reporting zero warnings",
                PRODUCT_FILENAME,
            )

            return {
                "count": 0,
                "zone_count": 0,
                "warnings": [],
                "metadata": {
                    "product_id": PRODUCT_ID,
                    "product_title": None,
                    "area_summary": None,
                    "phenomena_summary": None,
                    "advice": None,
                    "next_issue": None,
                    "issue_time": None,
                    "expiry_time": None,
                    "product_phase": None,
                    "product_status": None,
                    "affected_areas": [],
                    "added_areas": [],
                    "removed_areas": [],
                    "last_updated": datetime.now(timezone.utc).isoformat(),
                    "attribution": (
                        "Data provided by the Australian Bureau of Meteorology"
                    ),
                    "source": (
                        f"ftp://{FTP_HOST}{FTP_DIRECTORY}/{PRODUCT_FILENAME}"
                    ),
                },
            }
        
        _LOGGER.debug(
            "%s found on BOM FTP; downloading warning product",
            PRODUCT_FILENAME,
        )

        # File exists: download and parse it normally.
        ftp.retrbinary(
            f"RETR {PRODUCT_FILENAME}",
            buffer.write,
            blocksize=16384,
        )

    finally:
        try:
            ftp.quit()
        except Exception:
            ftp.close()

    return parse_warning_xml(buffer.getvalue())



class BomWarningCoordinator(DataUpdateCoordinator):
    """Coordinator for BOM product IDQ21035."""

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name="BOM IDQ21035 Warnings",
            update_interval=UPDATE_INTERVAL,
        )
        # Previous successfully retrieved affected areas.
        # None means no successful baseline has been established yet.
        self._previous_areas: dict[str, str] | None = None

    async def _async_update_data(self) -> dict:
        """Fetch data and compare affected areas with the last successful update."""

        try:
            data = await self.hass.async_add_executor_job(_download_and_parse)
        except Exception as err:
            raise UpdateFailed(
                f"Unable to retrieve {PRODUCT_FILENAME}: {err}"
            ) from err

        # Build the current affected-area dictionary.
        current_areas = {
            area["area_id"]: area["name"]
            for area in data["metadata"].get("affected_areas", [])
            if area.get("area_id")
        }

        if self._previous_areas is None:
            # Establish a baseline on startup.
            # Do not notify about warnings already active before HA started.
            added_ids: set[str] = set()
            removed_ids: set[str] = set()

        else:
            previous_ids = set(self._previous_areas)
            current_ids = set(current_areas)

            # Identify changes using area IDs, not names or counts.
            added_ids = current_ids - previous_ids
            removed_ids = previous_ids - current_ids

        # Populate the new attributes.
        data["metadata"]["added_areas"] = [
            {
                "area_id": area_id,
                "name": current_areas[area_id],
            }
            for area_id in sorted(added_ids)
        ]

        data["metadata"]["removed_areas"] = [
            {
                "area_id": area_id,
                "name": self._previous_areas[area_id],
            }
            for area_id in sorted(removed_ids)
        ]

        # Only update the baseline after a successful download and parse.
        self._previous_areas = current_areas

        return data
