"""Pin the 333-tag copilot-events registry and its pinned token tables.

The literals in ``edcpe.state.tags`` are the authoritative pinned data
(wiki phrase list page 2026-12-29, shipped master snapshot 2026-12-29 and
the 90 ``EDCoPilot\\sounds\\User Samples`` folder names). These tests guard
the exact counts, ordering, spelling variants, exclusions, group labels and
token handling against accidental drift.
"""

from edcpe.state import tags

WIKI_NON_EDIE_TAGS = (
    "EDCoPilotPromotionAnnouncement",
    "ShipCorpList",
    "WelcomeStrongholdCarrierAllied",
    "StationDockedControlledByOwnFaction",
)

SQUADRON_CARRIER_TAGS = (
    "SquadronCarrierWelcome",
    "SquadronCarrierDockingGranted",
    "SquadronCarrierMemberOnDeck",
    "SquadronCarrierWelcomeReturn",
    "SquadronCarrierLaunch",
    "SquadonCarrierExitFireZone",
)

DELIVERY = frozenset({"BREATH", "CLEARTHROAT", "COUGH", "LAUGH", "SIGH", "YAWN"})

HELPER_TOKENS = frozenset(
    {
        "CustomCoPilotStandBy",
        "CustomStronghold",
        "CustomStationFarewell",
        "none",
        "none2",
    }
)

GENDER_TOKENS = frozenset(
    {"gf", "gfi", "gfh", "gp", "go", "gfpast", "g", "glike", "gneed"}
)


def test_owned_tags_shape_and_order():
    owned = tags.OWNED_TAGS
    assert isinstance(owned, tuple)
    assert len(owned) == 333
    assert len(set(owned)) == 333
    assert owned[0] == "DefaultCommanderAddress"
    assert owned[-1] == "EventWanted"


def test_owned_tags_spelling_variants_pinned():
    owned = set(tags.OWNED_TAGS)
    assert "FSSSignalCountAnnouncement" in owned
    assert "MurderedNthTimeToday" in owned
    assert "MurderedNthToday" not in owned
    assert "ExoNonCanonnSpecies" in owned
    assert "ExoNonCannonSpecies" in owned
    assert "ExoNonCanonnSpeciesNoEDMC" in owned
    assert "ExoNonCannonSpeciesNoEDMC" in owned


def test_excluded_tags_absent():
    owned = set(tags.OWNED_TAGS)
    excluded = (
        WIKI_NON_EDIE_TAGS
        + SQUADRON_CARRIER_TAGS
        + (
            "CustomStationFarewell",
            "CustomStationLaunchResponse",
            "CustomLinerReminder",
            "NoFireZoneExited",
            "TodaysCruise",
            "RandomShipName",
            "ExoCommentOnBio-",
            "FriendOnlineRED ONE-TWO",
            "CustomCoPilotStandByIfDateIs02-14",
        )
    )
    for name in excluded:
        assert name not in owned, name


def test_event_groups_membership():
    groups = tags.EVENT_GROUPS
    assert groups["FSSEarthlikeWorldDiscovered"] == "Exploration Events"
    assert groups["CustomCoPilotStandBy"] == "Startup & Shutdown Events"
    assert groups["WhiteDwarfWarning"] == "Supercharging Events"
    assert groups["EventFrameShiftDriveCharging"] == "In-game Event Events"
    assert groups["EventDocked"] == "User Sample Events"
    assert groups["BoardShipFromSRV"] == "Ship Control Events"
    assert groups["CustomScanDetected2"] == "Combat & Pilot Scans"
    assert groups["Crime_stationTamperingMinor"] == "Misc Master-only Events"
    assert set(groups) == set(tags.OWNED_TAGS)
    assert len(set(groups.values())) == 25


def test_event_shapes_all_plain():
    assert tags.EVENT_SHAPES == {tag: "plain" for tag in tags.OWNED_TAGS}


def test_token_tables_reference_owned_tags():
    owned = set(tags.OWNED_TAGS)
    assert set(tags.WIKI_EVENT_TOKENS) <= owned
    assert set(tags.SNAPSHOT_TOKENS) <= owned


def test_wiki_event_tokens_pinned():
    assert tags.WIKI_EVENT_TOKENS["FSSEarthlikeWorldDiscovered"] == (
        "$bodyShort",
        "$nth",
    )
    scanned = tags.WIKI_EVENT_TOKENS["ScannedWantedPilotComment"]
    assert "an" in scanned
    assert "insult" in scanned
    assert GENDER_TOKENS <= set(scanned)
    assert tags.WIKI_EVENT_TOKENS["MiningProspectorReport"] == (
        "materialPercentages",
    )


def test_snapshot_tokens_pinned():
    snapshot = tags.SNAPSHOT_TOKENS
    assert "$contentlevel" in snapshot["MiningProspectorReport"]
    assert "$coreMaterial" in snapshot["MiningCoreDetected"]
    assert "$parmSignalType" in snapshot["DisplayingHotspotSearchResults"]
    assert snapshot["CustomScanDetected2"] == ("pirateName",)
    assert snapshot["JoinedTelepresenceSession"] == ("$hostCommander",)
    remaining = snapshot["RemainingNeutronWaypointsAndJumpsInRoute"]
    assert "$waypointsRemaining" in remaining
    assert "$jumpsremaining" in remaining
    assert "Commander" in remaining


def test_snapshot_tokens_exclude_delivery_helper_and_style():
    for tag, tokens in tags.SNAPSHOT_TOKENS.items():
        token_set = set(tokens)
        assert token_set.isdisjoint(tags.DELIVERY_TOKENS), tag
        assert token_set.isdisjoint(HELPER_TOKENS), tag
        assert "STYLE" not in token_set, tag


def test_wiki_global_tokens_pinned():
    globals_ = tags.WIKI_GLOBAL_TOKENS
    assert isinstance(globals_, frozenset)
    assert len(globals_) == 31
    for token in (
        "shipAIName",
        "Commander",
        "cmdrname",
        "cmdraddress",
        "fcCaptain",
        "fcRefuel",
        "fcPioneerSupplies",
        "localdestination",
    ):
        assert token in globals_, token


def test_known_filters_and_delivery_tokens_pinned():
    assert tags.DELIVERY_TOKENS == DELIVERY
    assert tags.KNOWN_FILTERS == frozenset(
        {
            "allbusiness",
            "profanity",
            "dislikesmining",
            "flirt",
            "innuendo",
            "alcohol",
            "vegan",
            "notranslate",
            "crime_neutral",
            "crime_dislike",
            "crime_like",
            "toughlove",
            "CMDRisMale",
            "CMDRisFemale",
            "AIisMale",
            "AIisFemale",
            "XenoStance_Anti",
            "XenoStance_Peace",
            "XenoStance_Pro",
            "homesystem",
            "nothomesystem",
        }
    )


def test_event_sample_tags_pinned():
    samples = tags.EVENT_SAMPLE_TAGS
    assert isinstance(samples, tuple)
    assert len(samples) == 90
    assert samples[0] == "EventBattleStations"
    assert samples[-1] == "EventWanted"
    assert "EventDropAtStation - Coriolis" in samples
    assert "EventFSDCooldownComplete" in samples
    assert "EventFrameShiftDriveCharging" in samples
    assert "EventFrameShiftDriveCooldownComplete" in tags.OWNED_TAGS
    assert set(samples) <= set(tags.OWNED_TAGS)
