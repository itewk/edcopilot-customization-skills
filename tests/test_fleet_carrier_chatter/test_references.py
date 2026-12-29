"""Content tests for the fleet-carrier-chatter skill's six references.

Each reference has one subject and carries the contract phrases the workflow
relies on: the 43 tags, relationship tiers, officer tokens, allowed
tokens/voices formula, validation codes and delegation rules (``format.md``),
the environment/path/command reference, rules model, surgical push and git
flow (``workflow.md``), the four-phase interview (``interview.md``), the
make-sense writing brief (``writing-brief.md``), the independent review loop
(``review.md``) and the lore sources (``lore-sources.md``). Every relative
markdown link must resolve and every reference must link to at least one other
reference.
"""

import re
from pathlib import Path

import pytest

SKILL_DIR = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-fleet-carrier-chatter"
)
SKILL_MD = SKILL_DIR / "SKILL.md"
REFERENCES = SKILL_DIR / "references"

FORMAT = "format.md"
WORKFLOW = "workflow.md"
INTERVIEW = "interview.md"
WRITING_BRIEF = "writing-brief.md"
REVIEW = "review.md"
LORE = "lore-sources.md"

ALL_REFERENCES = (
    FORMAT,
    INTERVIEW,
    LORE,
    REVIEW,
    WORKFLOW,
    WRITING_BRIEF,
)

OWNER_TAGS = (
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

VISITOR_TAGS = (
    "WelcomeFleetCarrierVIP",
    "WelcomeFleetCarrierWingman",
    "WelcomeFleetCarrierSquadron",
    "WelcomeFleetCarrierFaction",
    "WelcomeFleetCarrierStandard",
    "DockingGrantedFleetCarrierVIP",
    "DockingGrantedFleetCarrierWingman",
    "DockingGrantedFleetCarrierSquadron",
    "DockingGrantedFleetCarrierFaction",
    "DockingGrantedFleetCarrierStandard",
    "DockedFleetCarrierVIP",
    "DockedFleetCarrierWingman",
    "DockedFleetCarrierSquadron",
    "DockedFleetCarrierFaction",
    "DockedFleetCarrierStandard",
    "FleetVIPOnDeck",
    "FleetWingmanOnDeck",
    "FleetSquadronOnDeck",
    "FleetFactionOnDeck",
    "FleetStandardOnDeck",
    "LaunchedFleetCarrierVIP",
    "LaunchedFleetCarrierWingman",
    "LaunchedFleetCarrierSquadron",
    "LaunchedFleetCarrierFaction",
    "LaunchedFleetCarrierStandard",
    "ExitFireZoneFleetCarrierVIP",
    "ExitFireZoneFleetCarrierWingman",
    "ExitFireZoneFleetCarrierSquadron",
    "ExitFireZoneFleetCarrierFaction",
    "ExitFireZoneFleetCarrierStandard",
)

OWNFC_TAGS = (
    "SocialSpaceChatterAdsOwnFCExclusive",
    "SocialSpaceChatterAdsOwnFCAdditional",
    "SocialSpaceChatterOwnFCExclusive",
    "SocialSpaceChatterOwnFCAdditional",
)

ALL_TAGS = OWNER_TAGS + VISITOR_TAGS + OWNFC_TAGS

OFFICER_ROLES = (
    ("fcRefuel", "Refuelling Officer"),
    ("fcRepair", "Repair Officer"),
    ("fcRearm", "Rearming Officer"),
    ("fcCommodities", "Commodities Officer"),
    ("fcVoucherRedemption", "Voucher Redemption Officer"),
    ("fcExploration", "Universal Cartographics Officer"),
    ("fcShipyard", "Shipyard Officer"),
    ("fcOutfitting", "Outfitting Officer"),
    ("fcCarrierFuel", "Tritium Fuel Officer"),
    ("fcBartender", "Bartender"),
    ("fcVistaGenomics", "Vista Genomics Officer"),
    ("fcBlackMarket", "Black Market representative"),
    ("fcPioneerSupplies", "Pioneer Supplies Officer"),
)

SERVICE_ROLE_TOKENS = (
    ("Captain", "fcCaptain"),
    ("Refuel", "fcRefuel"),
    ("Repair", "fcRepair"),
    ("Rearm", "fcRearm"),
    ("Commodities", "fcCommodities"),
    ("VoucherRedemption", "fcVoucherRedemption"),
    ("Exploration", "fcExploration"),
    ("Shipyard", "fcShipyard"),
    ("Outfitting", "fcOutfitting"),
    ("CarrierFuel", "fcCarrierFuel"),
    ("VistaGenomics", "fcVistaGenomics"),
    ("PioneerSupplies", "fcPioneerSupplies"),
    ("Bartender", "fcBartender"),
    ("BlackMarket", "fcBlackMarket"),
)

WIKI_GLOBAL_TOKENS = (
    "Commander",
    "Nice",
    "cmdrname",
    "cmdraddress",
    "myshipname",
    "fuellevels",
    "starsystem",
    "randomstarsystem",
    "stationname",
    "shipAIName",
    "mycallsign",
    "callsign",
    "othercallsign",
    "flightnum",
    "shipCorporation",
    "shipCorpShipType",
    "localdestination",
)

CANON_TERMS = (
    "Elite Dangerous",
    "game",
    "gamer",
    "gaming",
    "player",
    "players",
    "simulation",
    "simulated",
    "NPC",
    "NPCs",
    "respawn",
    "gameplay",
    "developer",
    "developers",
)

VALIDATION_CODES = (
    "rules",
    "encoding",
    "outside_block",
    "tag_unknown",
    "tag_duplicate",
    "updatedb_forbidden",
    "example_wrapper",
    "attribution_missing",
    "attribution_invalid",
    "tag_conflict",
    "replace_unexpected",
    "replace_missing",
    "replace_position",
    "voice_shape",
    "voice_unknown",
    "voice_name",
    "filter_unknown",
    "filter_position",
    "filter_missing",
    "filter_banned",
    "probability_forbidden",
    "token_unknown",
    "count_tag",
    "duplicate",
    "banned_word",
    "canon_meta",
    "ascii",
    "master_missing",
)

KNOWN_FILTERS = (
    "allbusiness",
    "profanity",
    "dislikesmining",
    "enjoysmining",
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
    "forcetannoy",
    "forceradio",
    "ignore_if_economy",
)

TIER_DEFINITIONS = (
    "the carrier owner has designated the visiting commander a VIP; the crew "
    "treats them as one of the owner's closest allies, with VIP courtesies "
    "and protocols.",
    "the carrier is owned by a member of the visiting commander's current wing "
    "(team); close ally of the owner, may name `fcOwner`.",
    "the carrier is owned by a member of the visiting commander's squadron; "
    "may name `fcOwnerSquadron`.",
    "the carrier is owned by a member of the same faction as the visiting "
    "commander; different squadrons can support the same faction; may name "
    "`fcOwnerFaction`.",
    "played when none of the above is true (owner greeting level ALL); a "
    "polite general visitor greeting, no special privileges; may name "
    "`fcOwner`.",
)

REFERENCE_LINK_RE = re.compile(r"\]\(([^)\s]+\.md)(?:#[^)]*)?\)")


def _read(name: str) -> str:
    path = REFERENCES / name
    assert path.is_file(), f"missing reference file: {path}"
    return path.read_text(encoding="utf-8")


def _lower(name: str) -> str:
    return _read(name).lower()


def _flat(text: str) -> str:
    return " ".join(text.split())


def _phases(text: str) -> dict[str, str]:
    """Split a reference at its ``## PHASE ...`` headings."""
    parts = re.split(r"(?m)^## (PHASE [^\n]+)\n", text)
    return {
        parts[index].strip(): parts[index + 1]
        for index in range(1, len(parts), 2)
    }


def _h2_sections(text: str) -> dict[str, str]:
    """Map each ``## Heading`` to the text under it."""
    parts = re.split(r"(?m)^## (.+)$", text)
    return {
        parts[index].strip(): parts[index + 1]
        for index in range(1, len(parts), 2)
    }


def _section(sections: dict[str, str], needle: str) -> str:
    for heading, body in sections.items():
        if needle.lower() in heading.lower():
            return body
    raise AssertionError(f"no ## heading contains {needle!r}")


class TestFormat:
    """The domain format the validator enforces."""

    def test_documents_all_43_tags_grouped_by_family(self):
        text = _read(FORMAT)
        for tag in ALL_TAGS:
            assert f"`@{tag}`" in text, f"format.md never names tag @{tag}"
        assert len(ALL_TAGS) == 43
        sections = _h2_sections(text)
        owner = _section(sections, "Owner events")
        visitor = _section(sections, "Visitor events")
        ownfc = _section(sections, "Own-carrier social-space events")
        for tag in OWNER_TAGS:
            assert f"`@{tag}`" in owner, f"owner section misses @{tag}"
        for tag in VISITOR_TAGS:
            assert f"`@{tag}`" in visitor, f"visitor section misses @{tag}"
        for tag in OWNFC_TAGS:
            assert f"`@{tag}`" in ownfc, f"own-FC section misses @{tag}"

    def test_documents_the_five_tiers_verbatim_and_precedence(self):
        lowered = _flat(_read(FORMAT)).lower()
        for definition in TIER_DEFINITIONS:
            assert definition.lower() in lowered, (
                f"format.md misses tier definition {definition[:50]!r}"
            )
        assert "precedence: vip > wingman > squadron > faction > standard" in lowered
        assert "relationship tiers" in lowered

    def test_documents_the_thirteen_officer_tokens_with_roles(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "13 officer" in lowered or "13 global officer" in lowered
        for token, role in OFFICER_ROLES:
            assert token in text, f"format.md misses officer token {token}"
            assert role in text, f"format.md misses officer role {role!r}"

    def test_documents_owner_side_and_visitor_lanes_and_officer_scope(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "owner-side" in lowered
        assert "visitor" in lowered
        assert "9 owner" in lowered
        assert "4 own-fc" in lowered
        assert "30" in lowered
        assert "officer roles" in lowered
        assert "owner-side only" in lowered or "only on owner-side" in lowered
        assert "fcCaptain" in text
        assert "fcOwnerCaptain" in text
        assert "fcOwnerSquadron" in text
        assert "fcOwnerFaction" in text
        assert "reject" in lowered
        assert "generic" in lowered
        assert "the 13 officer roles and `fccaptain` are allowed here only" in lowered
        assert "reject the officer roles and `fccaptain`" in lowered

    def test_documents_plot_scope_and_exclusive_additional_pools(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "visitor_plots" in text
        assert "owner-side" in lowered
        assert "exclusive" in lowered and "additional" in lowered
        assert "own_fc_ads" in text and "own_fc_chatter" in text
        assert "one per set" in lowered or "only one" in lowered
        assert "target 0" in lowered
        assert "general universe themes" in lowered or "general themes" in lowered
        assert "when `visitor_plots` is false" in lowered
        assert "when `visitor_plots` is true" in lowered
        assert "empty `tags` list means all owner-side tags" in lowered
        assert (
            "pattern matching any visitor tag is a `rules targets` finding"
            in lowered
        )
        assert "default `exclusive`" in lowered

    def test_documents_the_allowed_token_and_voice_formula(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "allowed token set for a tag" in lowered
        assert "wiki event tokens" in lowered
        assert "snapshot" in lowered
        assert "wiki global tokens" in lowered
        assert "officer tokens" in lowered
        assert "master" in lowered and "observation" in lowered
        for token in WIKI_GLOBAL_TOKENS:
            assert token in text, f"format.md misses wiki global token {token}"
        assert "case-insensitive" in lowered
        assert "$padNum" in text
        assert "strips" in lowered or "stripped" in lowered
        assert "voice tags" in lowered
        assert "before token scanning" in lowered
        assert "allowed voice set for a tag" in lowered
        assert "whitespace" in lowered
        assert "voice_name" in text
        assert "both the 13 officer tokens and `fccaptain`" in lowered
        assert "never allow the 13 officer tokens or `fccaptain`" in lowered
        assert (
            "on owner-side tags only, the 13 officer voices and `fccaptain`"
            in lowered
        )
        assert "visitor tags allow `fcownercaptain`/`stationname` only" in lowered

    def test_documents_service_role_token_table_and_installed_services_restriction(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        for role, token in SERVICE_ROLE_TOKENS:
            row = f"| `{role}` | `{token}` |"
            assert row in text, (
                f"format.md misses paired service role/token row {row!r}"
            )
        assert len(SERVICE_ROLE_TOKENS) == 14
        assert "14 service" in lowered or "14 journal" in lowered
        assert "installed_services" in text
        assert "carrierstats" in lowered
        assert "carriercrewservices" in lowered
        assert "journal" in lowered
        assert "owner-side" in lowered
        assert "after master" in lowered or "after the master" in lowered
        assert "token_unknown" in text and "voice_unknown" in text
        assert "invalid items are a rules finding" in lowered
        assert "rules targets" in lowered
        assert "validate" in lowered and "write" in lowered
        assert "empty" in lowered and "unrestricted" in lowered
        assert "visitor" in lowered and (
            "unaffected" in lowered or "not affected" in lowered
        )

    def test_documents_snapshot_baseline_and_master_missing_degradation(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "static baseline table" in lowered
        assert "master_missing" in text
        assert "warning" in lowered
        assert "degrade" in lowered or "degraded" in lowered
        assert "2026-12" in text

    def test_documents_all_voice_led_shape(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "voice-led" in lowered
        assert "all 43 tags are voice-led" in lowered
        assert "every content line" in lowered
        assert "begin" in lowered or "start" in lowered
        assert "multi-character conversation is one line" in lowered

    def test_documents_the_attribution_pair_verbatim_and_no_manifest(self):
        text = _read(FORMAT)
        assert "<!-- Prompted-By:" in text
        assert "Prompted-By:" in text
        assert (
            "<!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) "
            "using edcopilot-fleet-carrier-chatter@<version>"
        ) in text
        lowered = _flat(text).lower()
        assert "no manifest" in lowered
        assert "provenance" in lowered
        assert "attribution_missing" in text
        assert "attribution_invalid" in text
        assert "tag_conflict" in text
        assert "prompted-by" in lowered

    def test_documents_replace_as_a_global_option(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "REPLACE" in text
        assert "global option" in lowered
        assert "replace_shipped" in text
        assert "replace_unexpected" in text
        assert "replace_missing" in text
        assert "replace_position" in text

    def test_documents_filters_position_and_advoice_conventions(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        for name in KNOWN_FILTERS:
            assert name in text, f"format.md misses known filter {name}"
        assert "filter_unknown" in text
        assert "filter_position" in text
        assert "after the first voice tag" in lowered
        assert "filter_missing" in text
        assert "filter_banned" in text
        for tag in (
            "SocialSpaceChatterAdsOwnFCExclusive",
            "SocialSpaceChatterAdsOwnFCAdditional",
        ):
            assert f"`@{tag}`" in text, f"format.md misses ads tag @{tag}"
        assert "(forcetannoy)" in text
        assert "must carry `(forcetannoy)`" in text
        assert "(allbusiness)" in text
        assert "not used in generated content" in lowered or "banned" in lowered
        assert "(ignore_if_economy)" in text
        assert "optional" in lowered
        assert "AdVoice1" in text and "AdVoice6" in text
        assert "AdVoice2" in text
        assert "announcement-style" in lowered

    def test_documents_probability_example_and_updatedb_exclusions(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "{N}" in text
        assert "probability_forbidden" in text
        assert "anywhere" in lowered or "any way" in lowered or "no probability prefix" in lowered
        assert "[example]" in text
        assert "[\\example]" in text
        assert "example_wrapper" in text
        assert "UPDATEDB" in text
        assert "updatedb_forbidden" in text

    def test_documents_encoding_master_read_only_and_quirks(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        for marker in ("ASCII", "0x20", "0x7E", "UTF-8", "BOM", "utf-8-sig"):
            assert marker in text, f"format.md misses {marker!r}"
        assert "read-only" in lowered
        assert "never writes it" in lowered
        assert "quirk" in lowered
        assert "blank line closes" in lowered
        assert "unioned" in lowered or "union" in lowered
        assert "img_url=" in text
        assert "lowercased" in lowered
        assert "attribution comment lines are exempt" in lowered

    def test_documents_canon_meta_terms_verbatim(self):
        text = _read(FORMAT)
        lowered = text.lower()
        for term in CANON_TERMS:
            assert term in text, f"format.md misses canon meta-term {term!r}"
        assert "canon_as_reality" in text
        assert "word-boundary" in lowered or "word boundary" in lowered
        assert "banned_word" in text

    def test_documents_every_validation_code(self):
        text = _read(FORMAT)
        for code in VALIDATION_CODES:
            assert f"`{code}`" in text, f"format.md misses validation code {code!r}"

    def test_documents_validation_levels_and_live_mode(self):
        text = _read(FORMAT)
        lowered = _flat(text).lower()
        assert "warning" in lowered
        assert "errors never fail" not in lowered
        assert "warnings never fail" in lowered or "warnings do not fail" in lowered
        assert "--live" not in text or "validate --live" in text or "live`" in text
        assert "ignore" in lowered

    def test_links_to_sibling_references(self):
        text = _read(FORMAT)
        for target in (WORKFLOW, WRITING_BRIEF, LORE):
            assert f"]({target})" in text, (
                f"format.md never links to {target}"
            )


class TestWorkflow:
    """Environment variables, paths, commands, payload, push, runtime git."""

    def test_documents_the_environment_resolution_chains(self):
        text = _read(WORKFLOW)
        lowered = text.lower()
        for name in (
            "EDCFC_EDCOPILOT_ROOT",
            "EDCG_EDCOPILOT_ROOT",
            "EDCFC_CONTENT_ROOT",
            "EDCG_CONTENT_DEFINITIONS_ROOT",
            "EDCFC_STATE_DIR",
            "EDCFC_AUTO_COMMIT",
            "edcopilot-customization-generator.toml",
            "[roots]",
            "C:/EDCoPilot",
        ):
            assert name in text, f"workflow.md misses {name!r}"
        assert text.index("EDCFC_EDCOPILOT_ROOT") < text.index(
            "EDCG_EDCOPILOT_ROOT"
        )
        assert text.index("EDCG_EDCOPILOT_ROOT") < text.index("[roots]")
        assert text.index("[roots]") < text.index("C:/EDCoPilot")
        assert "working directory" in lowered or "cwd" in lowered
        assert "commander" in lowered
        assert "prompted_by" in text

    def test_every_environment_variable_the_code_reads_is_documented(self):
        source = (
            SKILL_DIR
            / "scripts"
            / "edcfc"
            / "common"
            / "config.py"
        ).read_text(encoding="utf-8")
        names = set(re.findall(r"EDCFC_[A-Z_]+", source))
        names |= set(re.findall(r"EDCG_[A-Z_]+", source))
        assert names, "config.py reads no EDCFC_*/EDCG_* variables"
        workflow = _read(WORKFLOW)
        missing = sorted(name for name in names if name not in workflow)
        assert not missing, (
            f"workflow.md does not document environment variables: {missing}"
        )

    def test_documents_the_content_state_and_live_paths(self):
        text = _read(WORKFLOW)
        for path in (
            "context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json",
            "generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt",
            "generated/README.md",
            "User custom files/EDCoPilot.SpeechExtensions.Custom.txt",
            "working/EDCoPilot.SpeechExtensions.txt",
            "edcopilot-customization-generator.toml",
            "<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom."
            "<YYYYMMDDTHHMMSS>.txt",
        ):
            assert path in text, f"workflow.md misses path {path!r}"

    def test_documents_the_rules_model_schema_and_key_order(self):
        text = _read(WORKFLOW)
        blocks = re.findall(r"```json\n(.*?)\n```", text, re.DOTALL)
        assert blocks, "workflow.md has no JSON schema block"
        schema = blocks[0]
        keys = re.findall(r'^\s{2}"([a-z_]+)":', schema, re.MULTILINE)
        assert keys == [
            "replace_shipped",
            "target_total",
            "target_overrides",
            "own_fc_ads",
            "own_fc_chatter",
            "themes",
            "plots",
            "visitor_plots",
            "tone",
            "visitor_tone",
            "installed_services",
            "banned_words",
            "lore_sources",
            "canon_as_reality",
            "language",
        ], f"workflow.md rules schema keys drifted: {keys}"
        lowered = _flat(text).lower()
        assert "fifteen keys" in lowered
        assert "`name`, `description`, `lore`, `count`, `percent`" in text
        assert "`name`, `description`, `lore`, `count`, `percent`, `tags`" in text
        assert '"pattern"' in text or "`pattern`" in text
        assert "defaults before configuration" in lowered
        assert "`replace_shipped` is `false`" in text
        assert "`target_total` is `null`" in text
        assert "`own_fc_ads` and `own_fc_chatter` are `\"exclusive\"`" in text
        assert "`visitor_plots` is `false`" in text
        assert "`visitor_tone` is empty" in text
        assert "`installed_services` is empty" in text
        assert "`canon_as_reality` is `true`" in text
        assert '`language` is `"English"`' in text
        assert "`themes`" in text and "`plots`" in text

    def test_rules_schema_block_is_the_empty_defaults_and_says_no_plots_ship(self):
        import json

        from edcfc.state.rules import (
            DEFAULT_TONE_RULE,
            SCHEMA_KEYS,
            default_rules,
        )

        text = _read(WORKFLOW)
        blocks = re.findall(r"```json\n(.*?)\n```", text, re.DOTALL)
        assert blocks, "workflow.md has no JSON schema block"
        data = json.loads(blocks[0])
        assert list(data) == list(SCHEMA_KEYS)
        assert data == default_rules().to_dict()
        assert data["themes"] == [] and data["plots"] == []
        assert data["banned_words"] == [] and data["lore_sources"] == []
        assert data["own_fc_ads"] == "exclusive"
        assert data["own_fc_chatter"] == "exclusive"
        assert data["visitor_plots"] is False
        assert data["visitor_tone"] == []
        assert data["installed_services"] == []
        assert data["tone"] == [DEFAULT_TONE_RULE]
        assert data["canon_as_reality"] is True
        assert data["language"] == "English"
        lowered = _flat(text).lower()
        assert "no suggested plots or creative content are built in" in lowered
        assert "the built-in defaults are `canon_as_reality: true`" in lowered
        assert "default `tone` rule" in lowered
        assert "`tone` contains the default sci-fi inspiration rule" in lowered
        assert "science-fiction shows and books" in lowered
        for example in ("The Expanse", "Firefly", "Star Trek", "Battlestar Galactica"):
            assert example in text, f"workflow.md misses sci-fi example {example!r}"

    def test_documents_own_fc_pools_modes_and_confirmation(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "own_fc_ads" in text and "own_fc_chatter" in text
        assert "exclusive" in lowered and "additional" in lowered
        assert "one per set" in lowered or "only one" in lowered
        assert "unselected" in lowered
        assert "target 0" in lowered
        assert "confirm" in lowered
        assert "default" in lowered and "exclusive" in lowered
        assert "edcfc.py rules set own_fc_ads" in text
        assert "edcfc.py rules set own_fc_chatter" in text
        own_fc = text.split("### Own-FC pools and modes", 1)[1].split(
            "### Visitor target recommendation", 1
        )[0]
        own_fc_lowered = _flat(own_fc).lower()
        assert (
            "interview asks the human to confirm it before changing to"
            in own_fc_lowered
        )
        assert "default is `\"exclusive\"`" in own_fc_lowered

    def test_documents_visitor_plots_scope_semantics(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "visitor_plots" in text
        assert "owner-side tags" in lowered
        assert "empty `tags`" in text or "`[]`" in text
        assert "when `visitor_plots` is false" in lowered
        assert "when `visitor_plots` is true" in lowered
        assert "visitor tag" in lowered
        assert "rules targets" in lowered
        assert "edcfc.py rules set visitor_plots" in text
        assert "FleetCarrierOwner*" in text
        assert "SocialSpaceChatter*OwnFC*" in text
        assert (
            "plot '<name>' tag scope matches visitor tag(s) but visitor_plots "
            "is false" in lowered
        )

    def test_documents_visitor_tone_and_target_recommendation(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "visitor_tone" in text
        assert "edcfc.py rules list-set visitor_tone" in text
        assert "all business" in lowered
        assert "humour" in lowered or "humor" in lowered
        assert "other elements" in lowered
        assert "recommend 5" in lowered
        assert "30 visitor tags" in lowered
        assert "interview guidance" in lowered
        assert "not a hard-coded target" in lowered
        assert "edcfc.py rules set target_total 5" in text
        assert 'edcfc.py rules target-add "FleetCarrierOwner*"' in text
        assert 'edcfc.py rules target-add "SocialSpaceChatter*OwnFC*"' in text
        assert "rules targets" in lowered

    def test_documents_migration_from_older_rules_files(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "older rules" in lowered or "migration" in lowered
        assert "load" in lowered
        assert "older ten-key rules file" in lowered
        assert "the missing keys inherit the defaults" in lowered
        assert "exclusive" in lowered
        assert "visitor_plots" in lowered
        assert "visitor_tone" in lowered
        assert "installed_services" in lowered
        assert "inherit `[]`" in lowered or "inherit the default `[]`" in lowered
        assert "unrestricted" in lowered
        assert "edcfc.py rules list-set installed_services" in text
        assert "unselected own-fc tag is target 0" in lowered
        assert "edcfc.py rules set own_fc_ads additional" in lowered
        assert "count_tag" in lowered
        assert "top-up" in lowered
        assert "never trim" in lowered
        assert "full rewrite" in lowered
        assert "adjusted rules targets" in lowered

    def test_commands_table_documents_new_rule_keys(self):
        text = _read(WORKFLOW)
        set_rows = [
            line for line in text.splitlines()
            if line.startswith("| `edcfc.py rules set")
        ]
        assert set_rows, "workflow.md has no rules set command row"
        row = set_rows[0]
        for key in ("own_fc_ads", "own_fc_chatter", "visitor_plots"):
            assert key in row, f"rules set command row misses {key!r}"
        list_rows = [
            line for line in text.splitlines()
            if line.startswith("| `edcfc.py rules list-set")
        ]
        assert list_rows, "workflow.md has no rules list-set command row"
        assert "visitor_tone" in list_rows[0]
        assert "installed_services" in list_rows[0]
        list_row_lower = list_rows[0].lower()
        assert "persisted as given" in list_row_lower
        assert "not validated by `list-set`" in list_row_lower
        assert "rules` finding" in list_row_lower

    def test_documents_journal_environment_resolution_and_read_only_scan(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "EDCFC_JOURNAL_DIR" in text
        assert "EDCPH_JOURNAL_DIR" in text
        assert "EDCG_JOURNAL_DIR" in text
        assert text.index("EDCFC_JOURNAL_DIR") < text.index("EDCPH_JOURNAL_DIR")
        assert text.index("EDCPH_JOURNAL_DIR") < text.index("EDCG_JOURNAL_DIR")
        assert (
            "%USERPROFILE%\\Saved Games\\Frontier Developments\\Elite Dangerous"
            in text
        )
        assert "whitespace" in lowered
        assert "read-only" in lowered
        assert "never written" in lowered or "journals are never written" in lowered

    def test_documents_carrier_services_command_output_and_read_only(self):
        text = _read(WORKFLOW)
        rows = [
            line for line in text.splitlines()
            if line.startswith("| `edcfc.py carrier-services`")
        ]
        assert rows, "workflow.md has no carrier-services command row"
        row = rows[0]
        assert "journal" in row.lower()
        assert "read-only" in row.lower() or "never" in row.lower()
        assert "always exits 0" in row.lower() or "0" in row
        flat = _flat(text)
        for phrase in (
            "edcfc: carrier: <name> (<callsign>, FleetCarrier <carrier_id>)",
            "edcfc: installed services:",
            "edcfc: not installed:",
            "edcfc: installed tokens:",
            "edcfc: no fleet carrier services found in journals: <journal_dir>",
        ):
            assert phrase in flat, f"workflow.md misses carrier-services output {phrase!r}"

    def test_documents_installed_services_semantics_and_cli(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "installed_services" in text
        assert "edcfc.py rules list-set installed_services" in text
        assert "empty `installed_services`" in lowered or "empty list" in lowered
        assert "unrestricted" in lowered
        assert "owner-side" in lowered
        assert "token_unknown" in text and "voice_unknown" in text
        assert "are a `rules` finding" in lowered
        assert "rules targets" in lowered
        assert "validate" in lowered and "write" in lowered
        assert (
            "service tokens and voices outside the confirmed list — including "
            "`fccaptain` when `fccaptain` is not confirmed — are removed"
            in lowered
        )
        assert "master observation" in lowered or "master observations" in lowered
        assert "visitor" in lowered and (
            "unaffected" in lowered or "unchanged" in lowered
        )

    def test_documents_journal_scanner_and_replay_notes(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "journal.*.log" in lowered
        assert "carrierstats" in lowered
        assert "carriercrewservices" in lowered
        assert "carrierid" in lowered
        assert "carriertype" in lowered
        assert "squadroncarrier" in lowered and "ignored" in lowered
        assert "malformed" in lowered and "skipped" in lowered
        assert "latest" in lowered
        assert "replay" in lowered
        assert "optional" in lowered or "when present" in lowered

    def test_documents_theme_balance_and_plot_quota_scope_rules(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "single kind" in lowered
        assert "mix count and percent" in lowered
        assert "largest fractional remainder" in lowered
        assert "ties in declaration order" in lowered
        assert "floor" in lowered
        assert "every line belongs to one theme" in lowered or (
            "every line belongs to a theme" in lowered
        )
        assert "at most one plot" in lowered
        assert "unplotted lines are allowed" in lowered
        assert "part of the set" in lowered or "only part of the set" in lowered
        assert "empty `tags`" in text or "`[]` = all tags" in text or "`[]`" in text
        assert "tag-scoped plot" in lowered
        assert "matches no owned tag" in lowered
        assert (
            "tag scope matches visitor tag(s) but visitor_plots is false"
            in lowered
        )
        assert "exceeds its scope budget" in lowered
        assert "sum of all plot quotas" in lowered or "plot quotas sum to" in lowered
        assert "mixed count/percent plots are allowed" in lowered
        assert "planning and review rule" in lowered
        assert "do not check" in lowered

    def test_documents_every_command_and_exit_code(self):
        text = _read(WORKFLOW)
        flat = _flat(text)
        lowered = text.lower()
        assert "0 success" in lowered
        assert "1 refused/findings" in lowered
        assert "2 usage error" in lowered
        for command in (
            "edcfc.py doctor",
            "edcfc.py carrier-services",
            "edcfc.py rules show",
            "edcfc.py rules set",
            "edcfc.py rules list-set",
            "edcfc.py rules target-add",
            "edcfc.py rules target-remove",
            "edcfc.py rules targets",
            "edcfc.py rules theme-add",
            "edcfc.py rules theme-edit",
            "edcfc.py rules theme-remove",
            "edcfc.py rules plot-add",
            "edcfc.py rules plot-edit",
            "edcfc.py rules plot-remove",
            "edcfc.py validate",
            "edcfc.py content",
            "edcfc.py write",
            "edcfc.py push",
            "edcfc.py status",
            "edcfc.py version",
        ):
            assert command in flat, f"workflow.md never names {command!r}"
        for flag in (
            "--live",
            "--payload",
            "--co-author",
            "--tag",
            "--all-tags",
            "--description",
            "--lore",
            "--count",
            "--percent",
        ):
            assert flag in text, f"workflow.md never names flag {flag!r}"
        assert "always exits 0" in lowered

    def test_documents_the_payload_shape(self):
        text = _read(WORKFLOW)
        for field in (
            '"blocks"',
            '"tag"',
            '"lines"',
            '"provenance"',
            '"prompted_by"',
            '"model"',
            '"thinking_level"',
        ):
            assert field in text, f"workflow.md misses payload field {field}"
        lowered = _flat(text).lower()
        assert "complete content set" in lowered
        assert "unknown payload keys are ignored" in lowered
        assert "duplicate tag" in lowered
        assert "unknown tag" in lowered
        assert "effective target 0" in lowered or "target 0" in lowered
        assert "inserts `replace`" in lowered or "inserts replace" in lowered

    def test_documents_surgical_merge_semantics(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "append the block" in lowered
        assert "at eof" in lowered
        assert "in place" in lowered
        assert "target 0" in lowered
        assert "refuse" in lowered
        assert "System-Colonization" in text
        assert "NPC-Phrases" in text
        assert "station-events" in lowered
        assert "preserved verbatim" in lowered
        assert "consecutive comment run" in lowered
        assert "user comment" in lowered
        assert "no write, no backup, no commit" in lowered
        assert "live fleet-carrier blocks already up to date" in lowered

    def test_documents_runtime_commit_and_output_lines(self):
        text = _read(WORKFLOW)
        flat = _flat(text)
        lowered = flat.lower()
        assert "feat: deploy fleet carrier events custom file" in text
        assert "Co-authored-by: <value>" in text
        assert "EDCFC_AUTO_COMMIT" in text
        assert "runtime commit: <short-sha>" in flat
        assert (
            "auto-commit disabled: commit the live file in the runtime repository"
            in flat
        )
        assert "backup: <path>" in flat
        assert "no previous live content to back up" in flat
        assert (
            "live fleet-carrier blocks already up to date (<N> block(s)); "
            "no backup or commit"
        ) in flat
        assert "git status --porcelain --untracked-files=all" in flat
        assert "dirty" in lowered
        assert "subprocess" in lowered
        assert "git history" in lowered
        assert "stdlib" in lowered

    def test_documents_backups_runtime_and_non_git_semantics(self):
        text = _read(WORKFLOW)
        lowered = text.lower()
        assert (
            "<state_dir>/backups/EDCoPilot.SpeechExtensions.Custom."
            "<YYYYMMDDTHHMMSS>.txt"
        ) in text
        assert "UTC" in text
        assert "-1" in text and "-2" in text
        assert "non-git" in lowered
        assert "missing or 0-byte live file is not backed up" in lowered
        assert "atomic" in lowered or "atomically" in lowered
        assert "utf-8-sig" in lowered
        assert "os.linesep" in text
        assert "dominant newline" in lowered
        assert "UTF-8 without BOM" in text
        assert "LF" in text and "CRLF" in text

    def test_documents_top_up_preconditions_and_provenance_ruling(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "never trim" in lowered
        assert "exceeds a target" in lowered
        assert "removed from the rules" in lowered
        assert "stop and ask the human" in lowered
        assert "full rewrite" in lowered
        assert "adjusted rules targets" in lowered
        assert "top-up provenance ruling" in lowered
        assert "carried over unchanged keeps its parsed provenance" in lowered
        assert "stamped with the current payload's provenance" in lowered
        assert "never stamps blocks it did not author" in lowered
        assert "provenance" in lowered

    def test_documents_status_and_doctor_lines(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        for label in (
            "content root",
            "edcopilot root",
            "rules",
            "generated",
            "live",
            "python",
            "custom files folder",
            "runtime repo",
            "speech extensions master",
            "speech extensions live",
        ):
            assert label in lowered, f"workflow.md misses status/doctor label {label!r}"
        assert "not configured" in lowered
        assert "configured" in lowered
        assert "tag(s)" in lowered and "phrase(s)" in lowered
        assert "theme(s)" in lowered and "plot(s)" in lowered
        assert "in sync with generated" in lowered
        assert "differs from generated" in lowered
        assert "replace" in lowered and "supplement" in lowered
        assert "OK" in text and "FAIL" in text and "WARN" in text
        assert "warn" in lowered
        assert "never move the exit code" in lowered
        assert "always exits 0" in lowered
        assert "corrupt rules" in lowered or "corrupt rules file" in lowered

    def test_documents_closed_before_push_restart_and_test(self):
        text = _read(WORKFLOW)
        lowered = _flat(text).lower()
        assert "must be closed" in lowered
        assert "restart" in lowered
        assert "the user's action" in lowered
        assert "in-game test" in lowered or "test fleet carrier events in game" in lowered

    def test_documents_the_git_flow(self):
        text = _read(WORKFLOW)
        lowered = text.lower()
        assert "context/fleet-carrier-events/*" in text
        assert "generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt" in text
        assert "generated/README.md" in text
        assert "feat: fleet carrier chatter — <summary>" in text
        assert "fix: fleet carrier chatter — <summary>" in text
        assert "feat: deploy fleet carrier events custom file" in text
        assert (
            "Co-authored-by: 🤖 OpenCode (<model(s)>) <noreply@opencode.ai>"
            in text
        )
        assert "content repository" in lowered
        assert "runtime deployed-output repository" in lowered
        assert "edcfc.py push --co-author" in text
        assert "never commit the live" in lowered
        assert "<state_dir>/backups/" in text

    def test_links_to_sibling_references(self):
        text = _read(WORKFLOW)
        for target in (FORMAT, INTERVIEW, WRITING_BRIEF, REVIEW, LORE):
            assert f"]({target})" in text, (
                f"workflow.md never links to {target}"
            )


class TestInterview:
    """The four-phase interview and preview gate."""

    def test_has_exactly_four_phases_in_order(self):
        text = _read(INTERVIEW)
        headings = re.findall(r"(?m)^## PHASE [^\n]+", text)
        expected = [
            "## PHASE 1: MODE & UPDATE",
            "## PHASE 2: CONTENT PLAN",
            "## PHASE 3: VOICE, TONE & LORE RULES",
            "## PHASE 4: PREVIEW",
        ]
        assert headings == expected

    def test_runs_one_phase_at_a_time_prefilled_from_rules_show_and_content(self):
        lowered = _lower(INTERVIEW)
        assert "one phase at a time" in lowered
        assert "wait for" in lowered
        assert "edcfc.py rules show" in lowered
        assert "edcfc.py content" in lowered
        assert "pre-fill" in lowered

    def test_phase_1_asks_mode_update_and_replace_shipped(self):
        phase = _phases(_read(INTERVIEW))["PHASE 1: MODE & UPDATE"]
        lowered = _flat(phase).lower()
        assert "top-up" in lowered
        assert "default" in lowered
        assert "never trim" in lowered
        assert "full rewrite" in lowered
        assert "edcfc.py content" in lowered
        assert "exceeds a target" in lowered
        assert "removed from the rules" in lowered
        assert "stop and ask" in lowered
        assert "adjusted rules targets" in lowered
        assert "replace_shipped" in lowered
        assert "supplement" in lowered
        assert "REPLACE" in phase
        assert "global option" in lowered
        assert "edcfc.py rules set replace_shipped" in lowered

    def test_phase_2_asks_the_content_plan_themes_and_plots(self):
        phase = _phases(_read(INTERVIEW))["PHASE 2: CONTENT PLAN"]
        lowered = _flat(phase).lower()
        assert "target_total" in lowered
        assert "null" in lowered
        assert "integers >= 0" in lowered or "integer >= 0" in lowered
        assert "target_overrides" in lowered or "target override" in lowered
        assert "pattern" in lowered and "count" in lowered
        assert "first matching override wins" in lowered
        assert "edcfc.py rules target-add" in lowered
        assert "edcfc.py rules target-remove" in lowered
        assert "excludes" in lowered
        assert "theme" in lowered
        assert "every line belongs to" in lowered
        assert "edcfc.py rules theme-add" in lowered
        assert "edcfc.py rules theme-edit" in lowered
        assert "edcfc.py rules theme-remove" in lowered
        assert "plot" in lowered
        assert "running storyline" in lowered
        assert "edcfc.py rules plot-add" in lowered
        assert "edcfc.py rules plot-edit" in lowered
        assert "edcfc.py rules plot-remove" in lowered
        assert "--tag" in phase
        assert "at most one plot" in lowered
        assert "part of the set" in lowered
        assert "edcfc.py rules targets" in lowered
        assert "theme balance" in lowered
        assert "plot balance" in lowered

    def test_phase_2_asks_own_fc_modes_visitor_plots_and_visitor_target(self):
        phase = _phases(_read(INTERVIEW))["PHASE 2: CONTENT PLAN"]
        lowered = _flat(phase).lower()
        assert "own_fc_ads" in lowered and "own_fc_chatter" in lowered
        assert "exclusive" in lowered and "additional" in lowered
        assert "edcfc.py rules set own_fc_ads" in lowered
        assert "edcfc.py rules set own_fc_chatter" in lowered
        assert "default" in lowered and "recommend" in lowered
        assert "ask the human to confirm the mode for each pair" in lowered
        assert "default and recommended choice is **exclusive**" in lowered
        assert "visitor_plots" in lowered
        assert "edcfc.py rules set visitor_plots true" in lowered
        assert "recommendation no" in lowered or "recommend no" in lowered
        assert "owner-side" in lowered
        assert "we recommend 5 phrase lines for the 30 visitor tags" in lowered
        assert "target_total 5" in lowered
        assert "30 visitor tags" in lowered
        assert "FleetCarrierOwner*" in phase
        assert "SocialSpaceChatter*OwnFC*" in phase
        assert "empty plot `tags` scope covers only owner-side tags" in lowered
        assert (
            "tag scope matches visitor tag(s) but visitor_plots is false"
            in lowered
        )

    def test_phase_2_first_item_is_the_carrier_services_check(self):
        text = _read(INTERVIEW)
        phase = _phases(text)["PHASE 2: CONTENT PLAN"]
        lowered = _flat(phase).lower()
        services_pos = phase.lower().find("carrier services check")
        target_pos = phase.lower().find("default phrase target")
        assert services_pos != -1, "Phase 2 has no Carrier services check"
        assert target_pos != -1
        assert services_pos < target_pos, (
            "Carrier services check must be the first Phase 2 item"
        )
        assert "edcfc.py carrier-services" in phase
        assert "edcfc.py rules list-set installed_services" in phase
        assert "edcfc.py rules show" in phase
        for phrase in (
            "carrier",
            "name",
            "callsign",
            "installed",
            "not installed",
            "crew name",
            "token",
        ):
            assert phrase in lowered, f"interview.md services check misses {phrase!r}"
        assert "ask" in lowered and "confirm" in lowered
        assert "correct" in lowered
        assert "no journal" in lowered or "not found" in lowered or "none found" in lowered
        assert "corrected list" in lowered
        assert "never silently trust" in lowered
        assert "never write content for" in lowered and "uninstalled" in lowered
        assert "empty" in lowered and "unrestricted" in lowered

    def test_persist_as_you_go_summary_lists_the_new_keys(self):
        text = _read(INTERVIEW)
        persist = text.split("Persist as you go:", 1)[1].split(
            "## PHASE 1", 1
        )[0]
        items = persist.split("\n- ")
        scalar_item = next(item for item in items if "scalar keys" in item)
        list_item = next(item for item in items if "list keys" in item)
        for key in ("own_fc_ads", "own_fc_chatter", "visitor_plots"):
            assert key in scalar_item, (
                f"interview persist scalar summary misses {key}"
            )
        assert "`visitor_tone`" in list_item
        for key in ("tone", "installed_services", "banned_words", "lore_sources"):
            assert f"`{key}`" in list_item
        assert "rules set" in scalar_item
        assert "rules list-set" in list_item

    def test_phase_3_asks_visitor_tone_style(self):
        phase = _phases(_read(INTERVIEW))["PHASE 3: VOICE, TONE & LORE RULES"]
        lowered = _flat(phase).lower()
        assert "visitor_tone" in lowered
        assert "edcfc.py rules list-set visitor_tone" in lowered
        assert "all business" in lowered
        assert "humour" in lowered or "humor" in lowered
        assert "other elements" in lowered
        assert "other commanders" in lowered or "other people's carriers" in lowered

    def test_phase_3_asks_voice_tone_and_lore_rules_in_the_own_rules_file(self):
        phase = _phases(_read(INTERVIEW))["PHASE 3: VOICE, TONE & LORE RULES"]
        lowered = _flat(phase).lower()
        assert "own rules file" in lowered
        assert "not shared" in lowered
        assert "tone" in lowered
        assert "banned_words" in lowered
        assert "lore_sources" in lowered
        assert "canon_as_reality" in lowered
        assert "literal reality" in lowered
        assert "never a game" in lowered
        assert "simulation" in lowered
        assert "language" in lowered
        assert "edcfc.py rules list-set" in lowered
        assert "edcfc.py rules set" in lowered

    def test_phase_4_is_the_preview_gate(self):
        phase = _phases(_read(INTERVIEW))["PHASE 4: PREVIEW"]
        lowered = _flat(phase).lower()
        assert "1–2" in phase or "1-2" in phase
        assert "sample" in lowered
        assert "major tag" in lowered
        assert "major theme" in lowered
        assert "plot" in lowered
        assert "quota" in lowered
        assert "approv" in lowered
        assert "before full generation" in lowered
        assert "do not proceed" in lowered
        assert "edcfc.py rules targets" in lowered

    def test_never_invent_lore_facts(self):
        lowered = _flat(_read(INTERVIEW)).lower()
        assert "never invent" in lowered
        assert "ask" in lowered

    def test_plots_are_supplied_by_the_human_not_suggested(self):
        text = _read(INTERVIEW)
        lowered = _flat(text).lower()
        assert "never invent or suggest plots" in lowered
        assert "leave `plots` empty" in lowered
        assert "no tone is pre-filled" not in lowered
        for removed in (
            "child is constantly getting lost",
            "tools keep being borrowed",
            "dry, characterful",
        ):
            assert removed not in lowered, (
                f"interview.md still carries suggested creative content: "
                f"{removed!r}"
            )

    def test_default_tone_rule_is_prefilled_and_confirmed_with_the_human(self):
        text = _read(INTERVIEW)
        phase = _flat(_phases(text)["PHASE 3: VOICE, TONE & LORE RULES"])
        lowered = phase.lower()
        assert "default tone rule is pre-filled" in lowered
        assert "show it" in lowered and "confirm with the human" in lowered
        assert "keep, edit or replace" in lowered
        assert "science-fiction shows and books" in lowered
        assert "inspiration" in lowered
        assert "direct references" in lowered
        assert "crossovers" in lowered
        assert "edcfc.py rules list-set tone" in lowered
        for example in ("The Expanse", "Firefly", "Star Trek", "Battlestar Galactica"):
            assert example in phase, f"interview.md misses sci-fi example {example!r}"

    def test_links_to_sibling_references(self):
        text = _read(INTERVIEW)
        for target in (FORMAT, WORKFLOW, WRITING_BRIEF, REVIEW, LORE):
            assert f"]({target})" in text, (
                f"interview.md never links to {target}"
            )


class TestWritingBrief:
    """The make-sense checklist, tier register, plot weaving and examples."""

    def test_make_sense_checklist(self):
        text = _read(WRITING_BRIEF)
        lowered = _flat(text).lower()
        assert "make sense" in lowered
        assert "fits its event" in lowered or "line fits its event" in lowered
        assert "tier" in lowered
        assert "owner" in lowered and "visitor" in lowered
        assert "own-carrier" in lowered or "own-fc" in lowered
        assert "officer" in lowered
        assert "characterisation" in lowered
        assert "reads as an exchange" in lowered
        assert "token substitution fitness" in lowered
        assert "literal prose" in lowered
        assert "documented" in lowered
        assert "global tokens" in lowered
        assert "officer tokens" in lowered
        assert "helper-token library" in lowered or "master helper" in lowered
        assert "every line starts with" in lowered or "every content line begins" in lowered
        assert "allowed voice" in lowered
        assert "filters" in lowered
        assert "probability prefix" in lowered
        assert "canon as reality" in lowered
        assert "banned words" in lowered
        assert "ASCII" in text
        assert "duplicates" in lowered

    def test_tier_register_and_own_fc_semantics(self):
        text = _read(WRITING_BRIEF)
        lowered = _flat(text).lower()
        for tier in ("vip", "wingman", "squadron", "faction", "standard"):
            assert tier in lowered
        assert "honoured ally" in lowered
        assert "wingmate" in lowered and "ally" in lowered
        assert "fellow member" in lowered
        assert "fcownersquadron" in lowered
        assert "same-faction" in lowered
        assert "fcownerfaction" in lowered
        assert "polite general visitor" in lowered
        assert "no perks" in lowered
        assert "fcownercaptain" in lowered
        assert "exclusive" in lowered and "additional" in lowered
        assert "own-carrier-only" in lowered or "own carrier" in lowered

    def test_owner_visitor_lanes_officer_scope_and_visitor_tone(self):
        text = _read(WRITING_BRIEF)
        lowered = _flat(text).lower()
        assert "owner-side" in lowered
        assert "visitor lane" in lowered or "visitor events" in lowered
        assert "general universe" in lowered
        assert "visitor_tone" in lowered
        assert "falls back to" in lowered or "falling back to" in lowered
        assert "visitor_plots" in lowered
        assert "officer roles" in lowered
        assert "fccaptain" in lowered
        assert "owner-side only" in lowered or "only on owner-side" in lowered
        assert "selected mode" in lowered or "only the selected" in lowered
        assert "exclusive" in lowered and "additional" in lowered
        assert "recommend" in lowered and "5" in lowered
        assert "generic" in lowered

    def test_filters_probability_and_advoice_conventions(self):
        text = _read(WRITING_BRIEF)
        lowered = _flat(text).lower()
        assert "no probability prefix" in lowered or "probability prefix" in lowered
        assert "{N}" in text
        assert "(forcetannoy)" in text
        assert "(allbusiness)" in text
        assert "(ignore_if_economy)" in text
        assert "advoice2" in lowered and "advoice6" in lowered
        assert "advoice1" in lowered
        assert "announcement-style" in lowered
        assert "announcement style" in lowered or "station-announcement" in lowered
        assert "advoice misuse" in lowered or "misuse" in lowered

    def test_plot_weaving_and_pacing(self):
        text = _read(WRITING_BRIEF)
        lowered = _flat(text).lower()
        assert "plot weaving" in lowered
        assert "belongs to its plot" in lowered or "belongs to that plot" in lowered
        assert "tag scope" in lowered
        assert "running gag" in lowered or "running gags" in lowered
        assert "hijack" in lowered
        assert "unplotted" in lowered
        assert "on-theme" in lowered or "on its theme" in lowered
        assert "theme" in lowered and "plot" in lowered
        assert "quota" in lowered
        assert "pacing" in lowered
        assert "never invent a plot" in lowered
        assert "no plots are built in" in lowered
        assert "write no plotted lines" in lowered
        for removed in (
            "child repeatedly getting lost",
            "repair officer's tools",
        ):
            assert removed not in lowered, (
                f"writing-brief.md still carries a suggested plot example: "
                f"{removed!r}"
            )

    def test_officer_tokens_and_fccaptain_are_owner_side_only(self):
        text = _read(WRITING_BRIEF)
        lowered = _flat(text).lower()
        qualifier = (
            "officer tokens and `fccaptain` only on owner-side events; "
            "visitor tags use `fcownercaptain`/`fcowner*`/`stationname`"
        )
        assert lowered.count(qualifier) >= 2, (
            "writing-brief.md must qualify both checklist item 7 and the "
            "token substitution fitness intro"
        )
        assert "13 officer tokens" in lowered

    def test_scifi_inspiration_without_direct_reference(self):
        text = _read(WRITING_BRIEF)
        lowered = _flat(text).lower()
        assert "sci-fi inspiration without direct reference" in lowered
        assert "science-fiction shows and books" in lowered
        assert "inspiration" in lowered
        assert "quote" in lowered or "quotation" in lowered
        assert "name-drop" in lowered
        assert "crossovers" in lowered
        assert "elite dangerous is the only reality" in lowered
        assert "direct reference is a review finding" in lowered
        for example in ("The Expanse", "Firefly", "Star Trek", "Battlestar Galactica"):
            assert example in text, (
                f"writing-brief.md misses sci-fi example {example!r}"
            )

    def test_canon_as_reality_bans_game_player_simulation_words(self):
        text = _read(WRITING_BRIEF)
        lowered = text.lower()
        assert "game" in lowered
        assert "player" in lowered
        assert "simulation" in lowered
        assert "Elite Dangerous" in text
        assert "fourth wall" in lowered
        for term in CANON_TERMS:
            assert term in text, f"writing-brief.md misses canon term {term!r}"

    def test_has_explicit_good_and_bad_examples(self):
        text = _read(WRITING_BRIEF)
        assert "## Good example" in text
        assert "## Bad example" in text
        good = text.split("## Good example", 1)[1].split("## Bad example", 1)[0]
        bad = text.split("## Bad example", 1)[1]
        assert "```" in good and "```" in bad
        voice_re = re.compile(r"^\[<[^>]+>\]", re.MULTILINE)
        good_lines = [
            line
            for line in good.splitlines()
            if line.startswith("[<")
        ]
        assert good_lines, "Good example has no voice-led lines"
        for line in good_lines:
            assert voice_re.match(line), f"Good example line is not voice-led: {line[:40]}"
        assert "Why it works" in text
        assert "Why it fails" in text
        lowered = _flat(text).lower()
        assert "non-sequitur" in lowered or "does not" in lowered

    def test_installed_carrier_services_section_and_checklist(self):
        text = _read(WRITING_BRIEF)
        assert "## Installed carrier services" in text
        sections = _h2_sections(text)
        section = _section(sections, "installed carrier services")
        lowered = _flat(section).lower()
        assert "installed_services" in lowered
        assert "non-empty" in lowered
        assert "officer roles" in lowered
        assert "voices" in lowered and "tokens" in lowered
        assert (
            "officer roles, officer voices, officer tokens, `fccaptain` and "
            "department references" in lowered
        )
        assert "department" in lowered
        assert "uninstalled" in lowered
        assert "bartender" in lowered
        assert "vista genomics" in lowered
        assert "universal cartographics" in lowered
        assert "visitor events" in lowered and "never use officer roles" in lowered
        assert "empty" in lowered and "no restriction" in lowered
        assert "human" in lowered
        assert "interview" in lowered or "journal" in lowered
        checklist = text.split("## The \"make sense\" checklist", 1)[1].split(
            "## Token substitution fitness", 1
        )[0]
        checklist_lowered = _flat(checklist).lower()
        assert "installed carrier services" in checklist_lowered
        assert "installed_services" in checklist_lowered
        assert (
            "officer roles, officer voices, officer tokens, `fccaptain` and "
            "department references" in checklist_lowered
        )
        assert "uninstalled" in checklist_lowered

    def test_links_to_sibling_references(self):
        text = _read(WRITING_BRIEF)
        for target in (FORMAT, REVIEW, LORE, WORKFLOW):
            assert f"]({target})" in text, (
                f"writing-brief.md never links to {target}"
            )


class TestReview:
    """The independent review loop: inputs, checklist, severities, fallback."""

    def test_documents_the_fresh_context_reviewer_and_template(self):
        text = _read(REVIEW)
        lowered = _flat(text).lower()
        assert "assets/reviewer-prompt.md" in text
        assert "fresh context" in lowered
        assert "never the session that wrote" in lowered or "never authoring session" in lowered
        assert "rules file" in lowered
        assert "rules targets" in lowered
        assert "generated family file" in lowered or "fleet-carrier-events.txt" in lowered
        assert "format.md" in text
        assert "writing-brief.md" in text
        assert "lore-sources.md" in text

    def test_checklist_covers_mechanical_and_judgement(self):
        text = _read(REVIEW)
        lowered = _flat(text).lower()
        assert "mechanical" in lowered
        assert "judgement" in lowered
        for phrase in (
            "makes sense",
            "characterisation",
            "lore accuracy",
            "token",
            "duplicat",
            "tone",
            "canon as reality",
            "banned words",
            "tier",
            "theme balance",
            "plot balance",
            "scope",
            "probability",
            "forcetannoy",
            "ascii",
        ):
            assert phrase in lowered, f"review.md checklist misses {phrase!r}"

    def test_sci_fi_inspiration_without_direct_reference(self):
        review_text = _read(REVIEW)
        lowered = _flat(review_text).lower()
        assert "sci-fi inspiration without direct reference" in lowered
        assert "direct references" in lowered
        assert "quotations" in lowered
        assert "name-drops" in lowered
        assert "crossovers" in lowered
        assert "inspiration" in lowered
        assert "direct reference" in lowered and "finding" in lowered
        assert "default tone rule" in lowered
        for example in ("The Expanse", "Firefly", "Star Trek", "Battlestar Galactica"):
            assert example in review_text, (
                f"review.md misses sci-fi example {example!r}"
            )
        prompt_text = (
            SKILL_DIR / "assets" / "reviewer-prompt.md"
        ).read_text(encoding="utf-8")
        prompt_flat = _flat(prompt_text)
        prompt_lowered = prompt_flat.lower()
        assert "sci-fi inspiration without direct reference" in prompt_lowered
        assert "direct references" in prompt_lowered
        assert "quotations" in prompt_lowered
        assert "name-drops" in prompt_lowered
        assert "crossovers" in prompt_lowered
        assert "default tone rule" in prompt_lowered
        assert "direct reference" in prompt_lowered and "finding" in prompt_lowered
        for example in ("The Expanse", "Firefly", "Star Trek", "Battlestar Galactica"):
            assert example in prompt_flat, (
                f"reviewer-prompt.md misses sci-fi example {example!r}"
            )

    def test_checklist_covers_owner_visitor_lanes_and_modes(self):
        review_text = _read(REVIEW)
        prompt_text = (
            SKILL_DIR / "assets" / "reviewer-prompt.md"
        ).read_text(encoding="utf-8")
        for label, text in (
            ("review.md", review_text),
            ("reviewer-prompt.md", prompt_text),
        ):
            lowered = _flat(text).lower()
            assert "owner-side" in lowered, f"{label} misses owner-side"
            assert "officer roles" in lowered, f"{label} misses officer roles"
            assert "fccaptain" in lowered, f"{label} misses fccaptain"
            assert "visitor_plots" in lowered, f"{label} misses visitor_plots"
            assert "visitor_tone" in lowered, f"{label} misses visitor_tone"
            assert "exclusive" in lowered and "additional" in lowered, (
                f"{label} misses the own-FC modes"
            )
            assert "unselected" in lowered, f"{label} misses unselected tag"
            assert "general universe" in lowered, (
                f"{label} misses general universe themes"
            )
            assert "rules targets" in lowered, f"{label} misses rules targets"
            assert (
                "matches the configured tone (including the default tone rule"
                in lowered
            ), f"{label} does not attach the default tone rule to tone"
            assert "avoids every configured banned word" in lowered, (
                f"{label} misses banned word check"
            )
            assert "banned word, including the default tone rule" not in lowered, (
                f"{label} attaches the default tone rule to banned words"
            )
            assert (
                "the 13 officer tokens and `fccaptain` only on owner-side events"
                in lowered
            ), f"{label} misses the officer token owner-side qualifier"
            assert (
                "the 13 officer voices and `fccaptain` only on owner-side events"
                in lowered
            ), f"{label} misses the officer voice owner-side qualifier"
            assert (
                "visitor events keep `fcownercaptain`, `fcowner*` and "
                "`stationname`" in lowered
            ), f"{label} misses the visitor token keep-list"

    def test_review_checks_confirmed_installed_services(self):
        for label, path in (
            ("review.md", REFERENCES / REVIEW),
            (
                "reviewer-prompt.md",
                SKILL_DIR / "assets" / "reviewer-prompt.md",
            ),
        ):
            text = path.read_text(encoding="utf-8")
            lowered = _flat(text).lower()
            assert "installed_services" in lowered, (
                f"{label} misses installed_services"
            )
            assert "confirmed installed" in lowered, (
                f"{label} misses confirmed installed services"
            )
            assert "uninstalled" in lowered, f"{label} misses uninstalled check"
            assert "department" in lowered, f"{label} misses department mentions"
            assert "officer roles" in lowered
            assert "officer voices" in lowered or "voices" in lowered
            assert "tokens" in lowered
            assert (
                "officer roles, officer voices, officer tokens and "
                "`fccaptain` on owner-side events are limited to the "
                "confirmed installed services" in lowered
            ), f"{label} misses fcCaptain in the installed-services check"
            assert "empty" in lowered and "no restriction" in lowered
            assert "journals" in lowered, (
                f"{label} must say the list comes from the rules, not journals"
            )
            assert "rules" in lowered

    def test_documents_severities_and_finding_format(self):
        text = _read(REVIEW)
        lowered = _flat(text).lower()
        assert "Critical" in text
        assert "Important" in text
        assert "Minor" in text
        assert "severity" in lowered
        assert "tag" in lowered
        assert "line number" in lowered or "line numbers" in lowered
        assert "issue" in lowered
        assert "suggested fix" in lowered or "fix" in lowered

    def test_documents_verdicts_and_fix_loop(self):
        text = _read(REVIEW)
        lowered = _flat(text).lower()
        assert "Verdict: PASS" in text
        assert "Verdict: CHANGES REQUIRED" in text
        assert "3 review rounds" in lowered
        assert "re-run" in lowered
        assert "edcfc.py write --payload" in text
        assert "edcfc.py validate" in text
        assert "re-review" in lowered
        assert "unresolved" in lowered
        assert "human" in lowered

    def test_documents_fallback_without_subagent(self):
        lowered = _flat(_read(REVIEW)).lower()
        assert "no subagent" in lowered
        assert "fresh session" in lowered
        assert "explicit checklist" in lowered
        assert "never silent self-approval" in lowered

    def test_links_to_sibling_references(self):
        text = _read(REVIEW)
        for target in (FORMAT, WRITING_BRIEF, LORE, WORKFLOW):
            assert f"]({target})" in text, (
                f"review.md never links to {target}"
            )


class TestLoreSources:
    """Where fleet-carrier lore facts come from and what is out of scope."""

    def test_names_this_skills_rules_and_the_content_repositories(self):
        text = _read(LORE)
        lowered = _flat(text).lower()
        assert "lore_sources" in lowered
        assert "themes" in lowered
        assert "plots" in lowered
        assert (
            "context/fleet-carrier-events/edcopilot-fleet-carrier-chatter.rules.json"
            in text
        )
        assert "context/systems/*.md" in text
        assert "context/systems/all.rules.toml" in text
        assert (
            "generated/EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt"
            in text
        )
        assert "existing fleet carrier content" in lowered or "existing content" in lowered

    def test_names_play_history_and_stable_canon(self):
        lowered = _flat(_read(LORE)).lower()
        assert "play history" in lowered
        assert "stable" in lowered
        assert "elite dangerous canon" in lowered

    def test_documents_visitor_lane_and_owner_side_plots(self):
        lowered = _flat(_read(LORE)).lower()
        assert "visitor" in lowered
        assert "general universe" in lowered
        assert "owner-side" in lowered or "owner's carrier" in lowered
        assert "crew lore" in lowered or "crew" in lowered
        assert "plots" in lowered
        assert "never invent" in lowered or "no invented facts" in lowered

    def test_forbids_inventing_specific_facts(self):
        lowered = _flat(_read(LORE)).lower()
        assert "never invent" in lowered or "do not invent" in lowered
        assert "names" in lowered
        assert "dates" in lowered
        assert "events" in lowered
        assert "ask" in lowered

    def test_journals_are_a_service_inventory_source_not_a_lore_source(self):
        text = _read(LORE)
        lowered = _flat(text).lower()
        assert "journal" in lowered
        assert "read-only" in lowered
        assert "service inventory" in lowered
        assert "not a lore source" in lowered or "not lore" in lowered
        assert "installed services" in lowered
        assert "confirmed" in lowered
        assert "installed_services" in lowered
        assert "rules" in lowered

    def test_links_to_sibling_references(self):
        text = _read(LORE)
        for target in (WRITING_BRIEF, INTERVIEW, FORMAT):
            assert f"]({target})" in text, (
                f"lore-sources.md never links to {target}"
            )


class TestReferenceCrossLinks:
    """Every reference is reachable and every relative link resolves."""

    @pytest.mark.parametrize(
        "path",
        sorted(REFERENCES.glob("*.md")),
        ids=lambda path: path.name,
    )
    def test_every_relative_markdown_link_resolves(self, path: Path):
        text = path.read_text(encoding="utf-8")
        targets = REFERENCE_LINK_RE.findall(text)
        assert targets, f"{path.name} links to no other markdown file"
        for target in targets:
            if "://" in target:
                continue
            resolved = (path.parent / target).resolve()
            assert resolved.is_file(), (
                f"{path.name} links to a missing file: {target}"
            )

    @pytest.mark.parametrize("name", ALL_REFERENCES)
    def test_each_reference_links_to_at_least_one_other_reference(self, name: str):
        path = REFERENCES / name
        text = path.read_text(encoding="utf-8")
        linked = {
            (path.parent / target).resolve()
            for target in REFERENCE_LINK_RE.findall(text)
            if "://" not in target
        }
        others = {
            (REFERENCES / other).resolve()
            for other in ALL_REFERENCES
            if other != name
        }
        assert linked & others, f"{name} links to no other reference"


class TestCrossDocumentContract:
    """Contract phrases that must hold across SKILL.md and the references."""

    def _all_docs(self) -> str:
        texts = [SKILL_MD.read_text(encoding="utf-8")]
        texts += [
            path.read_text(encoding="utf-8")
            for path in sorted(REFERENCES.glob("*.md"))
        ]
        return "\n".join(texts)

    def test_never_trim_and_the_over_target_stop_rule(self):
        lowered = _flat(self._all_docs()).lower()
        assert "never trim" in lowered
        assert "exceeds a target" in lowered
        assert "removed from the rules" in lowered
        assert "stop and ask the human" in lowered
        assert "full rewrite" in lowered
        assert "adjusted rules targets" in lowered

    def test_rules_reread_and_targets_are_documented(self):
        flat = _flat(self._all_docs())
        for command in (
            "edcfc.py doctor",
            "edcfc.py carrier-services",
            "edcfc.py rules show",
            "edcfc.py rules set",
            "edcfc.py rules list-set",
            "edcfc.py rules list-set installed_services",
            "edcfc.py rules target-add",
            "edcfc.py rules target-remove",
            "edcfc.py rules targets",
            "edcfc.py rules theme-add",
            "edcfc.py rules theme-edit",
            "edcfc.py rules theme-remove",
            "edcfc.py rules plot-add",
            "edcfc.py rules plot-edit",
            "edcfc.py rules plot-remove",
            "edcfc.py status",
            "edcfc.py content",
            "edcfc.py validate",
            "edcfc.py write --payload",
            "edcfc.py push --co-author",
        ):
            assert command in flat, f"skill docs never name {command!r}"

    def test_list_set_and_plot_edit_are_documented(self):
        flat = _flat(self._all_docs())
        assert "edcfc.py rules list-set" in flat
        assert "edcfc.py rules plot-edit" in flat

    def test_skill_md_links_every_reference_and_asset(self):
        text = SKILL_MD.read_text(encoding="utf-8")
        for target in ALL_REFERENCES:
            assert f"](references/{target})" in text, (
                f"SKILL.md never links to references/{target}"
            )
        assert "](assets/rules-example.json)" in text
        assert "](assets/reviewer-prompt.md)" in text
        assert "](assets/generated-readme.md)" in text
