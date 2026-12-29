"""Hermetic tests for the fleet-carrier-chatter 43-tag registry.

Every assertion pins a literal from the task brief: the canonical tag order,
the voice ledger shape, the wiki and snapshot token/voice tables, the officer
globals, the forced-tannoy social tags and the visitor tier tokens.
"""

from __future__ import annotations

from edcfc.state import tags

OWNER_TAG_NAMES = (
    "FleetCarrierOwnerWelcome",
    "FleetCarrierOwnerReturn",
    "FleetCarrierOwnerOnDeck",
    "FleetCarrierOwnerDockingGranted",
    "FleetCarrierOwnerDocked",
    "FleetCarrierOwnerCarrierJumped",
    "FleetCarrierOwnerLaunch",
    "FleetCarrierOwnerExitFireZone",
    "FleetCarrierOwnerGeneralChatter",
)

OWNFC_TAG_NAMES = (
    "SocialSpaceChatterAdsOwnFCExclusive",
    "SocialSpaceChatterAdsOwnFCAdditional",
    "SocialSpaceChatterOwnFCExclusive",
    "SocialSpaceChatterOwnFCAdditional",
)


def test_registry_has_43_owned_tags_in_canonical_order():
    """43 tags split 9/30/4 in the pinned canonical order, all unique."""
    assert len(tags.OWNED_TAGS) == 43
    assert len(tags.OWNER_TAGS) == 9
    assert len(tags.VISITOR_TAGS) == 30
    assert len(tags.OWNFC_TAGS) == 4
    assert tags.OWNED_TAGS == (
        tags.OWNER_TAGS + tags.VISITOR_TAGS + tags.OWNFC_TAGS
    )
    assert len(set(tags.OWNED_TAGS)) == 43

    assert tags.OWNED_TAGS[0] == "FleetCarrierOwnerWelcome"
    assert tags.OWNED_TAGS[-1] == "SocialSpaceChatterOwnFCAdditional"
    assert tuple(tags.OWNER_TAGS) == OWNER_TAG_NAMES
    assert tuple(tags.OWNFC_TAGS) == OWNFC_TAG_NAMES
    assert tags.VISITOR_TAGS[0] == "WelcomeFleetCarrierVIP"
    assert tags.VISITOR_TAGS[-1] == "ExitFireZoneFleetCarrierStandard"


def test_owner_side_tags_are_owner_and_own_fc():
    """Owner-side tags are the 9 owner tags plus the 4 own-FC tags."""
    assert tags.OWNER_SIDE_TAGS == tags.OWNER_TAGS + tags.OWNFC_TAGS
    assert len(tags.OWNER_SIDE_TAGS) == 13
    assert set(tags.OWNER_SIDE_TAGS).issubset(set(tags.OWNED_TAGS))
    assert set(tags.OWNER_SIDE_TAGS).isdisjoint(tags.VISITOR_TAGS)


def test_officer_role_scope_data():
    """Officer roles and fcCaptain are owner-side; wiki globals drop fcCaptain."""
    assert tags.OWNER_SIDE_TOKENS == frozenset({"fccaptain"})
    assert tags.OWNER_SIDE_VOICES == frozenset({"fccaptain"})
    assert tags.OWNER_SIDE_TOKENS == tags.OWNER_SIDE_VOICES
    assert "fcCaptain" not in tags.WIKI_GLOBAL_TOKENS
    assert len(tags.WIKI_GLOBAL_TOKENS) == 17
    assert tags.OFFICER_TOKENS == tags.OFFICER_VOICES
    assert len(tags.OFFICER_TOKENS) == 13
    assert len(tags.OFFICER_VOICES) == 13


def test_every_tag_is_voice_led():
    """Every one of the 43 tags has the voice-led event shape."""
    assert tags.EVENT_SHAPES == {tag: "voice-led" for tag in tags.OWNED_TAGS}


def test_every_tag_has_wiki_and_snapshot_entries():
    """Wiki and snapshot tables cover exactly the 43 owned tags."""
    owned = set(tags.OWNED_TAGS)
    assert set(tags.WIKI_EVENT_TOKENS) == owned
    assert set(tags.WIKI_EVENT_VOICES) == owned
    assert set(tags.SNAPSHOT_TOKENS) == owned
    assert set(tags.SNAPSHOT_VOICES) == owned


def test_service_role_tokens_cover_14_roles_and_match_officer_tokens():
    """The 14 CrewRole<->token pairs in canonical order; tokens equal officers+captain."""
    expected = (
        ("Captain", "fccaptain"),
        ("Refuel", "fcrefuel"),
        ("Repair", "fcrepair"),
        ("Rearm", "fcrearm"),
        ("Commodities", "fccommodities"),
        ("VoucherRedemption", "fcvoucherredemption"),
        ("Exploration", "fcexploration"),
        ("Shipyard", "fcshipyard"),
        ("Outfitting", "fcoutfitting"),
        ("CarrierFuel", "fccarrierfuel"),
        ("VistaGenomics", "fcvistagenomics"),
        ("PioneerSupplies", "fcpioneersupplies"),
        ("Bartender", "fcbartender"),
        ("BlackMarket", "fcblackmarket"),
    )
    assert tags.SERVICE_ROLE_TOKENS == expected
    assert len(tags.SERVICE_ROLE_TOKENS) == 14
    assert len({role for role, _token in tags.SERVICE_ROLE_TOKENS}) == 14
    assert len({token for _role, token in tags.SERVICE_ROLE_TOKENS}) == 14

    tokens = frozenset(token for _role, token in tags.SERVICE_ROLE_TOKENS)
    assert tags.SERVICE_TOKENS == tokens
    assert tags.SERVICE_TOKENS == tags.OWNER_SIDE_TOKENS | tags.OFFICER_TOKENS
    assert "fccaptain" in tags.SERVICE_TOKENS
    assert len(tags.SERVICE_TOKENS) == 14


def test_officer_globals_are_the_13_supported_tokens():
    """The officer token set is exactly the 13 supported globals."""
    expected = {
        "fcrefuel",
        "fcrepair",
        "fcrearm",
        "fccommodities",
        "fcvoucherredemption",
        "fcexploration",
        "fcshipyard",
        "fcoutfitting",
        "fccarrierfuel",
        "fcbartender",
        "fcvistagenomics",
        "fcblackmarket",
        "fcpioneersupplies",
    }
    assert tags.OFFICER_TOKENS == tags.OFFICER_VOICES
    assert len(tags.OFFICER_TOKENS) == 13
    assert tags.OFFICER_TOKENS == frozenset(expected)


def test_forced_tannoy_tags_are_the_two_own_fc_ads_tags():
    """Forced tannoy applies to exactly the two own-FC ads tags."""
    expected = (
        "SocialSpaceChatterAdsOwnFCExclusive",
        "SocialSpaceChatterAdsOwnFCAdditional",
    )
    assert tags.FORCE_TANNOY_TAGS == expected
    assert set(tags.FORCE_TANNOY_TAGS).issubset(tags.OWNFC_TAGS)


def test_visitor_tiers_carry_their_tier_tokens_and_voices():
    """Every visitor tag carries the pinned tier tokens and voices."""
    tiers = {
        "VIP": {
            "wiki_extra": ("fcownercaptain", "cmdrname", "stationname"),
            "wiki_tier": (),
            "snapshot": ("cmdrname", "fcOwnerCaptain"),
        },
        "Wingman": {
            "wiki_extra": ("fcownercaptain", "cmdrname", "fcowner", "stationname"),
            "wiki_tier": ("fcowner",),
            "snapshot": ("cmdrname", "fcOwner", "fcOwnerCaptain"),
        },
        "Squadron": {
            "wiki_extra": (
                "fcownercaptain",
                "cmdrname",
                "fcownersquadron",
                "stationname",
            ),
            "wiki_tier": ("fcownersquadron",),
            "snapshot": ("cmdrname", "fcOwnerCaptain", "fcOwnerSquadron"),
        },
        "Faction": {
            "wiki_extra": (
                "fcownercaptain",
                "cmdrname",
                "fcownerfaction",
                "stationname",
            ),
            "wiki_tier": ("fcownerfaction",),
            "snapshot": ("cmdrname", "fcOwnerCaptain", "fcOwnerFaction"),
        },
        "Standard": {
            "wiki_extra": ("fcownercaptain", "cmdrname", "fcowner", "stationname"),
            "wiki_tier": ("fcowner",),
            "snapshot": ("cmdrname", "fcOwner", "fcOwnerCaptain"),
        },
    }
    moments = (
        "WelcomeFleetCarrier{t}",
        "DockingGrantedFleetCarrier{t}",
        "DockedFleetCarrier{t}",
        "Fleet{t}OnDeck",
        "LaunchedFleetCarrier{t}",
        "ExitFireZoneFleetCarrier{t}",
    )

    for tier, spec in tiers.items():
        tier_tags = [moment.format(t=tier) for moment in moments]
        for tag in tier_tags:
            assert tag in tags.VISITOR_TAGS
            assert tags.WIKI_EVENT_VOICES[tag] == (
                "fcownercaptain",
                "stationname",
            ), tag
            for token in spec["wiki_extra"]:
                assert token in tags.WIKI_EVENT_TOKENS[tag], (tag, token)
            for token in spec["wiki_tier"]:
                assert token in tags.WIKI_EVENT_TOKENS[tag], (tag, token)

        # Tokens match across all six moments of a tier.
        expected_tokens = set(tags.WIKI_EVENT_TOKENS[tier_tags[0]])
        for tag in tier_tags[1:]:
            assert set(tags.WIKI_EVENT_TOKENS[tag]) == expected_tokens, tag

        # Snapshot tokens carry the tier tokens on the Welcome moment; the
        # remaining moments carry no snapshot tokens or voices.
        assert tags.SNAPSHOT_TOKENS[tier_tags[0]] == spec["snapshot"], tier
        assert tags.SNAPSHOT_VOICES[tier_tags[0]] == (
            "fcownercaptain",
            "stationname",
        ), tier
        for tag in tier_tags[1:]:
            assert tags.SNAPSHOT_TOKENS[tag] == (), tag
            assert tags.SNAPSHOT_VOICES[tag] == (), tag


def test_own_fc_social_voices_and_owner_tokens():
    """Own-FC social voices, owner tokens and snapshot tables are pinned."""
    ads_voices = (
        "advoice1",
        "advoice2",
        "advoice3",
        "advoice4",
        "advoice5",
        "advoice6",
    )
    chatter_voices = ("ship1", "ship2", "ship3")
    for tag in (
        "SocialSpaceChatterAdsOwnFCExclusive",
        "SocialSpaceChatterAdsOwnFCAdditional",
    ):
        assert tags.WIKI_EVENT_VOICES[tag] == ads_voices, tag
        assert tags.SNAPSHOT_VOICES[tag] == (), tag
    for tag in (
        "SocialSpaceChatterOwnFCExclusive",
        "SocialSpaceChatterOwnFCAdditional",
    ):
        assert tags.WIKI_EVENT_VOICES[tag] == chatter_voices, tag
        assert tags.SNAPSHOT_VOICES[tag] == (), tag

    assert "$padnum" in tags.WIKI_EVENT_TOKENS["FleetCarrierOwnerDockingGranted"]

    # Owner snapshot tokens per the pinned table.
    assert {
        tag: tags.SNAPSHOT_TOKENS[tag] for tag in OWNER_TAG_NAMES
    } == {
        "FleetCarrierOwnerWelcome": ("cmdrname", "fcCaptain"),
        "FleetCarrierOwnerReturn": (),
        "FleetCarrierOwnerOnDeck": ("cmdrname",),
        "FleetCarrierOwnerDockingGranted": ("$padNum", "cmdraddress", "stationNick"),
        "FleetCarrierOwnerDocked": ("cmdrname", "stationNick"),
        "FleetCarrierOwnerCarrierJumped": ("cmdrname",),
        "FleetCarrierOwnerLaunch": ("CustomStationLaunchResponse",),
        "FleetCarrierOwnerExitFireZone": (),
        "FleetCarrierOwnerGeneralChatter": ("LAUGH",),
    }

    # Owner snapshot voices per the pinned table.
    assert {
        tag: tags.SNAPSHOT_VOICES[tag] for tag in OWNER_TAG_NAMES
    } == {
        "FleetCarrierOwnerWelcome": ("stationname", "fccaptain"),
        "FleetCarrierOwnerReturn": ("fccaptain",),
        "FleetCarrierOwnerOnDeck": ("fccaptain", "stationname"),
        "FleetCarrierOwnerDockingGranted": ("stationname", "fccaptain"),
        "FleetCarrierOwnerDocked": ("stationname", "fccaptain"),
        "FleetCarrierOwnerCarrierJumped": ("fccaptain", "stationname"),
        "FleetCarrierOwnerLaunch": ("fccaptain", "stationname"),
        "FleetCarrierOwnerExitFireZone": ("fccaptain",),
        "FleetCarrierOwnerGeneralChatter": (
            "stationname",
            "fccaptain",
            "fcrefuel",
            "fcrepair",
            "fcrearm",
            "fccommodities",
            "fcvoucherredemption",
            "fcbartender",
            "fcexploration",
            "fcvistagenomics",
            "fcshipyard",
            "fcoutfitting",
            "fccarrierfuel",
            "fcblackmarket",
            "fcpioneersupplies",
        ),
    }
