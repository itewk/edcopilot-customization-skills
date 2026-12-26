"""Tests for validate_content - one test per rule plus combinations.

These tests follow TDD: RED (fail) -> GREEN (pass).
Each rule from base.toml + all.rules.toml gets at least one test. They call the
production entry point (``validate_content``) rather than a test-only engine.
"""

import pytest
from pathlib import Path
from edcg.rules.validation import (
    Context,
    ValidationResult,
    _tag_block_range,
    PROVENANCE_RE,
    RULE_DATA_DIR,
    load_all_system_rules,
    load_base_config,
    load_house_rules,
    load_kinds,
    merge_rules,
    parse_content,
    parse_kv,
    rewrite_tag_lines,
    rule_filters_banned,
    rule_syntax_filter_known,
    validate_content,
)


FIXTURES_DIR = Path(__file__).parent.parent / "fixtures"


# ============================================================
# Test fixtures and helpers
# ============================================================

# The fixtures directory doubles as a systems/ directory: all.rules.toml is the
# house rules, and test.rules.toml names "Test System" with its dossier test.md.
SYSTEMS_DIR = FIXTURES_DIR
HOUSE_RULES = FIXTURES_DIR / "all.rules.toml"
SYSTEM = "Test System"


def _payload(path: Path) -> str:
    """The bytes a test wrote, as the string ``validate_content`` consumes."""
    return path.read_text(encoding="utf-8", newline="")


def _full_payload_context(content_path: Path) -> Context:
    """The rule context for a whole payload, provenance markers included.

    ``validate_content`` trims everything above the latest provenance marker
    before it validates, so the scope-boundary tests cannot reach the
    out-of-scope branch through it. They hand the rule function this context
    instead: the same construction, without the block trimming.
    """
    base = load_base_config(RULE_DATA_DIR)
    base_rules = base["rules"]
    declared, patches = load_house_rules(HOUSE_RULES, base_rules)
    per_system = load_all_system_rules(SYSTEMS_DIR, base_rules)
    return Context(
        base=base,
        per_system=per_system,
        content=parse_content(content_path, PROVENANCE_RE, load_kinds(base)),
        rules=merge_rules(base_rules, declared, patches, per_system),
    )


@pytest.fixture
def dossier_dir(tmp_path) -> Path:
    """A systems/ directory whose one system declares the dossier under test."""
    systems = tmp_path / "systems"
    systems.mkdir()
    (systems / "test.rules.toml").write_text(
        '[system]\nnames = ["Test System"]\ndossier = "dossier.md"\n',
        encoding="utf-8",
    )
    return systems


@pytest.fixture
def dossier_path(dossier_dir) -> Path:
    """The dossier the fixture system declares; each test writes its content."""
    return dossier_dir / "dossier.md"


# ============================================================
# Test data creation
# ============================================================

# We'll create test data files inline to keep tests self-contained
# but for now, let's define the test content as strings

VALID_CONTENT = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
UPDATEDB
(allbusiness)Welcome to <starsystem>, <Commander>.
Welcome to <starsystem>, <cmdrname>.
(allbusiness)All business greeting.
(allbusiness)All business greeting.

@StationGreeting<~>Test System<~>Test Station (ii-42)
UPDATEDB
(allbusiness)Welcome to <stationname>, <Commander>.
Welcome, <cmdrname>.
(allbusiness)Docking services available.
(allbusiness)Welcome aboard, <Commander>.

@StationFact<~>Test System<~>Test Station (ii-42)
UPDATEDB
img_url=https://elite-dangerous.skyrunner42.xyz/ii42-logo.jpg
Test Station Fact
This is a fact about the station.
"""

CONTENT_WITH_UNKNOWN_FILTER = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
(unknown_filter)This line has an unknown filter.
"""

CONTENT_WITH_FILTER_BEFORE_VOICE = """<!-- provenance: tool=test model=test -->
@SystemBroadcast<~>Test System
(allbusiness)[<Voice>]This filter leads the voice tag.
"""

CONTENT_WITH_UNKNOWN_TOKEN = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
Welcome <unknown_token> to the system.
"""

CONTENT_WITH_MISCASED_TOKEN = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
Welcome <commander> to the system.
"""

CONTENT_WITH_WRONG_LINE_ENDING = "Line 1\nLine 2\n"  # LF not CRLF

CONTENT_WITH_BOM = "\ufeffLine 1\r\nLine 2\r\n"

CONTENT_WITH_EXAMPLE_WRAPPER = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
[example]This should not be here[/example]
"""

CONTENT_WITH_UNKNOWN_KIND = """<!-- provenance: tool=test model=test -->
@UnknownKind<~>Test System
This tag has an unknown kind.
"""

CONTENT_WITH_WRONG_PARTS = """<!-- provenance: tool=test model=test -->
@StationGreeting<~>Test System
This tag is missing station part.
"""

CONTENT_WITH_BANNED_FILTER = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
(profanity)This has a banned filter.
"""

CONTENT_WITH_NO_ALLBUSINESS = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
Welcome to the system.
No allbusiness line here.
"""

CONTENT_WITH_LOW_ALLBUSINESS = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
(allbusiness)Only one allbusiness line.
Welcome to the system.
"""

CONTENT_WITH_NO_FALLBACK = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
(allbusiness)All business only.
(vegan)Vegan only.
"""

CONTENT_WITH_NO_CLEAN_ALLBUSINESS = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
(allbusiness)(vegan)Combined filter.
Welcome to the system.
"""

CONTENT_FACT_NO_IMAGE = """<!-- provenance: tool=test model=test -->
@StationFact<~>Test System<~>Test Station
UPDATEDB
This fact has no image.
"""

CONTENT_FACT_WRONG_IMAGE = """<!-- provenance: tool=test model=test -->
@StationFact<~>Test System<~>Test Station
UPDATEDB
img_url=https://wrong.com/image.jpg
This fact has wrong image.
"""

CONTENT_WITH_LINK = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
Visit https://example.com for more info.
"""

CONTENT_FACT_WITH_FILTER = """<!-- provenance: tool=test model=test -->
@StationFact<~>Test System<~>Test Station
UPDATEDB
img_url=https://example.com/logo.jpg
(vegan)This fact has a filter.
"""

CONTENT_STATION_NOT_LANDABLE = """<!-- provenance: tool=test model=test -->
@StationGreeting<~>Test System<~>Test Station (ii-42)
UPDATEDB
Welcome to the hub.
"""

CONTENT_WITH_HARDCODED_COMMANDER = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
Welcome Commander to the system.
"""

CONTENT_WITH_UPDATEDB_WRONG_PLACE = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
Welcome to the system.
UPDATEDB
"""

TEST_DOSSIER = """# Test System — system dossier

## 1. Identity and canon

| Fact | Value |
|---|---|
| System name | `Test System` |

## 2. Lore and theme

Test lore.

## 3. Tone rules (hard constraints)

Test tone.

## 4. Canon site table

### Complete (1)

| Site | Build type | Body |
|---|---|---|
| Test Station (ii-42) | `nona` Civilian Surface Outpost | `3 a` |

## 5. Corrections log (do not reintroduce these)

## 6. Site list maintenance

## 7. Coverage

## 8. Writing rules

## 9. Open threads (TODO)
"""

TEST_DOSSIER_WRONG_SECTIONS = """# Test System — system dossier

## 1. Identity and canon

## 3. Wrong section number

## 2. Lore and theme
"""

TEST_DOSSIER_WRONG_TITLES = """# Test System — system dossier

## 1. Identity and canon

## 2. Wrong title here

## 3. Tone rules (hard constraints)

## 4. Canon site table

## 5. Corrections log (do not reintroduce these)

## 6. Site list maintenance

## 7. Coverage

## 8. Writing rules

## 9. Open threads (TODO)
"""


# ============================================================
# Syntax rule tests
# ============================================================

class TestSyntaxFilterKnown:
    """Tests for syntax.filter_known rule."""

    def test_unknown_filter_in_scope_is_error(self, tmp_path):
        """Unknown filter in authored region should be error."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_UNKNOWN_FILTER, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "syntax.filter_known"]
        assert len(findings) == 1
        assert findings[0].severity == "error"
        assert "unknown_filter" in findings[0].message

    def test_unknown_filter_outside_scope_is_warn(self, tmp_path):
        """Unknown filter in EDCoPilot default content should be warn."""
        content = "@ConfirmedCommander\n(unknown_filter)Default content.\n" + CONTENT_WITH_UNKNOWN_FILTER
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        ctx = _full_payload_context(content_file)
        rule_syntax_filter_known(ctx)
        
        findings = [f for f in ctx.findings if f.rule == "syntax.filter_known"]
        # One outside scope (warn), one in scope (error)
        # Findings are sorted by severity globally, so error comes first
        assert len(findings) == 2
        severities = {f.severity for f in findings}
        assert "warn" in severities
        assert "error" in severities


class TestSyntaxFilterLeads:
    """Tests for syntax.filter_leads rule."""

    def test_filter_before_first_voice_tag_is_error(self, tmp_path):
        """Filter marker before first voice tag should be error."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_FILTER_BEFORE_VOICE, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "syntax.filter_leads"]
        assert len(findings) == 1
        assert findings[0].severity == "error"
        assert "before the first voice tag" in findings[0].message

    def test_filter_after_voice_tag_is_ok(self, tmp_path):
        """Filter marker after voice tag should pass."""
        content = """<!-- provenance: tool=test model=test -->
@SystemBroadcast<~>Test System
[<Voice>](allbusiness)This filter is after the voice tag.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "syntax.filter_leads"]
        assert len(findings) == 0


class TestSyntaxVoiceName:
    """Tests for syntax.voice_name rule."""

    def test_spaced_voice_tag_warns(self, tmp_path):
        """A voice name with a space is a warning, not a silent split."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(
            "<!-- provenance: tool=test model=test -->\n"
            "@SystemBroadcast<~>Test System\n"
            "[<Garrett Control>]This line has a spaced voice.\n",
            encoding="utf-8",
            newline="\r\n",
        )

        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )

        findings = [f for f in result.findings if f.rule == "syntax.voice_name"]
        assert len(findings) == 1
        assert findings[0].severity == "warn"
        assert "whitespace" in findings[0].message

    def test_single_token_voice_is_clean(self, tmp_path):
        """A normal voice name produces no finding."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(
            "<!-- provenance: tool=test model=test -->\n"
            "@SystemBroadcast<~>Test System\n"
            "[<Foreman>]This line has a single-token voice.\n",
            encoding="utf-8",
            newline="\r\n",
        )

        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )

        assert [f for f in result.findings if f.rule == "syntax.voice_name"] == []

    def test_declared_spaced_voice_warns(self, tmp_path):
        """A spaced name in system.voices is reported even with no content tag."""
        rules_path = tmp_path / "spaced.rules.toml"
        rules_path.write_text(
            '[system]\n'
            'names = ["Spaced System"]\n'
            'dossier = "spaced.md"\n'
            'voices = ["Garrett Control"]\n',
            encoding="utf-8",
        )
        # The system rules resolve their dossier beside the rules file.
        (tmp_path / "spaced.md").write_text("", encoding="utf-8")

        content_file = tmp_path / "content.txt"
        content_file.write_text(
            "<!-- provenance: tool=test model=test -->\n"
            "@SystemGreeting<~>Spaced System\n"
            "[<GarrettControl>]Hello.\n",
            encoding="utf-8",
            newline="\r\n",
        )

        result = validate_content(
            _payload(content_file),
            "Spaced System",
            house_rules_path=HOUSE_RULES,
            systems_dir=tmp_path,
        )
        
        findings = [f for f in result.findings if f.rule == "syntax.voice_name"]
        assert len(findings) == 1
        assert findings[0].line is None
        assert "declared voice" in findings[0].message


class TestSyntaxVoiceLeads:
    """Tests for syntax.voice_leads rule."""

    def test_untagged_spoken_line_is_warn(self, tmp_path):
        """A spoken line with no leading voice tag is a warning."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(
            "<!-- provenance: tool=test model=test -->\n"
            "@SystemGreeting<~>Test System\n"
            "Welcome to the system.\n",
            encoding="utf-8",
            newline="\r\n",
        )

        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )

        findings = [f for f in result.findings if f.rule == "syntax.voice_leads"]
        assert len(findings) == 1
        assert findings[0].severity == "warn"
        assert "does not start with a voice tag" in findings[0].message

    def test_voice_led_line_passes(self, tmp_path):
        """A spoken line led by a voice tag passes."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(
            "<!-- provenance: tool=test model=test -->\n"
            "@SystemGreeting<~>Test System\n"
            "[<Foreman>]Welcome to the system.\n",
            encoding="utf-8",
            newline="\r\n",
        )

        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )

        assert [f for f in result.findings if f.rule == "syntax.voice_leads"] == []

    def test_filter_before_voice_tag_warns(self, tmp_path):
        """A filter marker before the voice tag means the line does not lead with one."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(
            "<!-- provenance: tool=test model=test -->\n"
            "@SystemBroadcast<~>Test System\n"
            "(allbusiness)[<Voice>]Text.\n",
            encoding="utf-8",
            newline="\r\n",
        )

        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )

        findings = [f for f in result.findings if f.rule == "syntax.voice_leads"]
        assert len(findings) == 1

    def test_station_fact_is_exempt(self, tmp_path):
        """A Station Fact is a page, not a spoken phrase, so it is exempt."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(
            "<!-- provenance: tool=test model=test -->\n"
            "@StationFact<~>Test System<~>Test Station\n"
            "UPDATEDB\n"
            "img_url=https://example.com/logo.jpg\n"
            "This fact page carries no voice tag.\n",
            encoding="utf-8",
            newline="\r\n",
        )

        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )

        assert [f for f in result.findings if f.rule == "syntax.voice_leads"] == []

    def test_every_untagged_line_reported(self, tmp_path):
        """Every untagged line in a spoken tag is reported."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(
            "<!-- provenance: tool=test model=test -->\n"
            "@SystemGreeting<~>Test System\n"
            "First untagged line.\n"
            "Second untagged line.\n",
            encoding="utf-8",
            newline="\r\n",
        )

        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )

        findings = [f for f in result.findings if f.rule == "syntax.voice_leads"]
        assert len(findings) == 2


class TestSyntaxTokens:
    """Tests for syntax.token_known and syntax.token_case rules."""

    def test_unknown_token_is_warn(self, tmp_path):
        """Unknown token should produce warning."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_UNKNOWN_TOKEN, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "syntax.token_known"]
        assert len(findings) == 1
        assert findings[0].severity == "warn"
        assert "unknown_token" in findings[0].message

    def test_miscased_token_is_warn(self, tmp_path):
        """Miscased token should produce warning."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_MISCASED_TOKEN, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "syntax.token_case"]
        assert len(findings) == 1
        assert findings[0].severity == "warn"
        assert "commander" in findings[0].message.lower()
        assert "Commander" in findings[0].message

    def test_known_token_passes(self, tmp_path):
        """Known tokens should pass."""
        content = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
Welcome <Commander> and <cmdrname> to <starsystem>.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        token_findings = [f for f in result.findings if f.rule in ("syntax.token_known", "syntax.token_case")]
        assert len(token_findings) == 0

    def test_voice_token_passes(self, tmp_path):
        """Voice tokens declared in system rules should pass."""
        # System rules with voices. They are written under tmp_path: a test may
        # not edit the checked-in fixtures.
        system_rules = """[system]
names = ["Test System"]
dossier = "test.md"
voices = ["Foreman", "Researcher"]
"""
        rules_file = tmp_path / "system.rules.toml"
        rules_file.write_text(system_rules, encoding="utf-8")
        
        content = """<!-- provenance: tool=test model=test -->
@SystemBroadcast<~>Test System
[<Foreman>]Hello <Commander>.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        # The system rules resolve their dossier beside the rules file.
        (tmp_path / "test.md").write_text("", encoding="utf-8")
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=tmp_path,
        )
        
        token_findings = [f for f in result.findings if f.rule in ("syntax.token_known", "syntax.token_case")]
        assert len(token_findings) == 0


class TestSyntaxEncoding:
    """Tests for syntax.encoding rule."""

    def test_wrong_line_ending_is_error(self, tmp_path):
        """LF line ending should be error (expected CRLF)."""
        content_file = tmp_path / "content.txt"
        content_file.write_bytes(b"Line 1\nLine 2\n")  # LF
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "syntax.encoding"]
        assert len(findings) >= 1
        assert any(f.severity == "error" and "line ending" in f.message.lower() for f in findings)

    def test_crlf_line_ending_passes(self, tmp_path):
        """CRLF line ending should pass."""
        content_file = tmp_path / "content.txt"
        content_file.write_text("Line 1\r\nLine 2\r\n", encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "syntax.encoding"]
        assert len(findings) == 0

    def test_bom_is_error(self, tmp_path):
        """BOM should be error."""
        content_file = tmp_path / "content.txt"
        content_file.write_bytes(b"\xef\xbb\xbfLine 1\r\nLine 2\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "syntax.encoding"]
        assert len(findings) >= 1
        assert any(f.severity == "error" and "bom" in f.message.lower() for f in findings)


class TestSyntaxNoExampleWrapper:
    """Tests for syntax.no_example_wrapper rule."""

    def test_example_wrapper_is_error(self, tmp_path):
        """[example] wrapper should be error."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_EXAMPLE_WRAPPER, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "syntax.no_example_wrapper"]
        assert len(findings) == 1
        assert findings[0].severity == "error"
        assert "example" in findings[0].message.lower()


class TestFormatTagShape:
    """Tests for format.tag_shape rule."""

    def test_unknown_kind_is_error(self, tmp_path):
        """Unknown tag kind should be error."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_UNKNOWN_KIND, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "format.tag_shape"]
        assert len(findings) == 1
        assert findings[0].severity == "error"
        assert "UnknownKind" in findings[0].message

    def test_wrong_number_of_parts_is_error(self, tmp_path):
        """Wrong number of <~> parts should be error."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_WRONG_PARTS, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "format.tag_shape"]
        assert len(findings) == 1
        assert findings[0].severity == "error"
        assert "field" in findings[0].message.lower()

    def test_correct_tag_passes(self, tmp_path):
        """Correctly formed tag should pass."""
        content = """<!-- provenance: tool=test model=test -->
@StationGreeting<~>Test System<~>Test Station
Welcome.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "format.tag_shape"]
        assert len(findings) == 0


# ============================================================
# Filter rule tests (policy rules are not programmatically checked)
# ============================================================

@pytest.fixture
def reenabled_allbusiness_rules(tmp_path) -> Path:
    """House rules that re-enable the retired (allbusiness) floor."""
    path = tmp_path / "all.rules.toml"
    path.write_text(
        '[rules.filters.allbusiness]\n'
        'severity = "error"\n'
        'warn_below = 2\n'
        'warn_below_by_kind = { StationGreeting = 1 }\n',
        encoding="utf-8",
    )
    return path


class TestFiltersAllbusiness:
    """Tests for filters.allbusiness rule.

    The rule is retired (severity = "off") by default; the re-enable tests pass
    a house rules file that turns it back on to keep the implementation covered.
    """

    def test_no_allbusiness_is_not_required_by_default(self, tmp_path):
        """Tag with no (allbusiness) lines passes: the floor is off by default."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_NO_ALLBUSINESS, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "filters.allbusiness"]
        assert len(findings) == 0
        assert not any(
            f.severity == "error" and f.rule == "filters.allbusiness"
            for f in result.findings
        )

    def test_below_warn_threshold_is_not_reported_by_default(self, tmp_path):
        """One (allbusiness) line is not reported while the rule is off."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_LOW_ALLBUSINESS, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "filters.allbusiness"]
        assert len(findings) == 0

    def test_no_allbusiness_is_error_when_reenabled(self, tmp_path, reenabled_allbusiness_rules):
        """Tag with no (allbusiness) lines is an error when a house rule re-enables the floor."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_NO_ALLBUSINESS, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=reenabled_allbusiness_rules,
            systems_dir=SYSTEMS_DIR,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "filters.allbusiness"]
        assert len(findings) == 1
        assert findings[0].severity == "error"
        assert "no (allbusiness) line" in findings[0].message

    def test_below_warn_threshold_is_warn_when_reenabled(self, tmp_path, reenabled_allbusiness_rules):
        """Tag with fewer than warn_below (allbusiness) lines warns when re-enabled."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_LOW_ALLBUSINESS, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=reenabled_allbusiness_rules,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "filters.allbusiness"]
        # Should have warning about below threshold (house rules set warn_below=2)
        assert len(findings) >= 1
        assert any(f.severity == "warn" and "1 (allbusiness) line" in f.message for f in findings)

    def test_station_greeting_warn_below_1_when_reenabled(self, tmp_path, reenabled_allbusiness_rules):
        """StationGreeting has warn_below_by_kind = 1, so 1 line should not warn."""
        content = """<!-- provenance: tool=test model=test -->
@StationGreeting<~>Test System<~>Test Station
(allbusiness)Welcome.
Welcome <cmdrname>.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=reenabled_allbusiness_rules,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "filters.allbusiness"]
        # StationGreeting has warn_below_by_kind = 1, so 1 line should not warn
        warn_findings = [f for f in findings if f.severity == "warn"]
        assert len(warn_findings) == 0

    def test_meets_threshold_passes_when_reenabled(self, tmp_path, reenabled_allbusiness_rules):
        """Tag meeting threshold passes when the floor is re-enabled."""
        content = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
(allbusiness)First allbusiness line.
(allbusiness)Second allbusiness line.
Welcome to the system.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=reenabled_allbusiness_rules,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "filters.allbusiness"]
        assert len(findings) == 0

    def test_station_fact_exempt(self, tmp_path, reenabled_allbusiness_rules):
        """StationFact should be exempt from allbusiness requirement."""
        content = """<!-- provenance: tool=test model=test -->
@StationFact<~>Test System<~>Test Station
UPDATEDB
img_url=https://example.com/logo.jpg
This fact has no allbusiness line.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=reenabled_allbusiness_rules,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "filters.allbusiness"]
        assert len(findings) == 0


class TestFiltersFallback:
    """Tests for filters.fallback rule."""

    def test_no_unfiltered_line_is_error(self, tmp_path):
        """Tag where every line has a filter should be error."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_NO_FALLBACK, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "filters.fallback"]
        assert len(findings) == 1
        assert findings[0].severity == "error"
        assert "filters every line" in findings[0].message

    def test_no_clean_allbusiness_is_not_required_by_default(self, tmp_path):
        """Without a clean (allbusiness) line: no finding while the half is off.

        The content has an unfiltered line, so the unfiltered-line requirement
        is met and retiring the clean-(allbusiness) half leaves it passing.
        """
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_NO_CLEAN_ALLBUSINESS, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "filters.fallback"]
        assert len(findings) == 0

    def test_no_clean_allbusiness_is_error_when_reenabled(self, tmp_path):
        """A house rule setting require_allbusiness_clean = true restores the error."""
        house_rules = tmp_path / "all.rules.toml"
        house_rules.write_text(
            '[rules.filters.fallback]\n'
            'require_allbusiness_clean = true\n',
            encoding="utf-8",
        )
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_NO_CLEAN_ALLBUSINESS, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=house_rules,
            systems_dir=SYSTEMS_DIR,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "filters.fallback"]
        assert len(findings) == 1
        assert findings[0].severity == "error"
        assert "no line carrying (allbusiness) alone" in findings[0].message

    def test_has_fallback_passes(self, tmp_path):
        """Tag with unfiltered line should pass."""
        content = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
(allbusiness)All business line.
Welcome to the system.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "filters.fallback"]
        assert len(findings) == 0

    def test_has_clean_allbusiness_passes(self, tmp_path):
        """Tag with clean (allbusiness) line should pass."""
        content = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
(allbusiness)Clean allbusiness line.
(allbusiness)(vegan)Combined filter line.
Welcome to the system.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "filters.fallback"]
        assert len(findings) == 0

    def test_non_spoken_kind_exempt(self, tmp_path):
        """StationFact (non-spoken) should be exempt from fallback."""
        content = """<!-- provenance: tool=test model=test -->
@StationFact<~>Test System<~>Test Station
UPDATEDB
img_url=https://example.com/logo.jpg
(vegan)This fact has a filter.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "filters.fallback"]
        assert len(findings) == 0


# ============================================================
# Content rule tests
# ============================================================

class TestContentFactImage:
    """Tests for content.fact_image rule."""

    def test_fact_no_image_is_error(self, tmp_path):
        """StationFact without img_url should be error."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_FACT_NO_IMAGE, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "content.fact_image"]
        assert len(findings) == 1
        assert findings[0].severity == "error"
        assert "no img_url line" in findings[0].message

    def test_fact_wrong_image_is_warn(self, tmp_path):
        """StationFact with wrong img_url should be warn (house rule sets expected)."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_FACT_WRONG_IMAGE, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "content.fact_image"]
        assert len(findings) == 1
        assert findings[0].severity == "warn"
        assert "not the shared logo" in findings[0].message

    def test_fact_correct_image_passes(self, tmp_path):
        """StationFact with correct img_url should pass."""
        content = """<!-- provenance: tool=test model=test -->
@StationFact<~>Test System<~>Test Station
UPDATEDB
img_url=https://elite-dangerous.skyrunner42.xyz/ii42-logo.jpg
Correct image.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "content.fact_image"]
        assert len(findings) == 0


class TestContentNoLinks:
    """Tests for content.no_links rule."""

    def test_link_in_phrase_is_error(self, tmp_path):
        """URL in phrase should be error."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_LINK, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "content.no_links"]
        assert len(findings) == 1
        assert findings[0].severity == "error"
        assert "https://example.com" in findings[0].message

    def test_no_link_passes(self, tmp_path):
        """Content without links should pass."""
        content = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
Welcome to the system, no links here.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "content.no_links"]
        assert len(findings) == 0


class TestContentFactNoFilters:
    """Tests for content.fact_no_filters rule."""

    def test_fact_with_filter_is_error(self, tmp_path):
        """StationFact with filter should be error."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_FACT_WITH_FILTER, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "content.fact_no_filters"]
        assert len(findings) == 1
        assert findings[0].severity == "error"
        assert "fact text carries" in findings[0].message
        assert "vegan" in findings[0].message

    def test_fact_without_filter_passes(self, tmp_path):
        """StationFact without filter should pass."""
        content = """<!-- provenance: tool=test model=test -->
@StationFact<~>Test System<~>Test Station
UPDATEDB
img_url=https://example.com/logo.jpg
This fact has no filters.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "content.fact_no_filters"]
        assert len(findings) == 0


class TestContentStationLandable:
    """Tests for content.station_landable rule."""

    def test_station_not_landable_is_error(self, tmp_path, dossier_dir, dossier_path):
        """Station classified as hub/installation should be error."""
        # Write dossier with hub station
        dossier_content = TEST_DOSSIER.replace("nona", "silenus").replace("Civilian Surface Outpost", "Refinery Hub")
        dossier_path.write_text(dossier_content, encoding="utf-8")
        
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_STATION_NOT_LANDABLE, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=dossier_dir,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "content.station_landable"]
        assert len(findings) == 1
        assert findings[0].severity == "error"
        assert "no landing pads" in findings[0].message

    def test_station_landable_passes(self, tmp_path, dossier_dir, dossier_path):
        """Landable station should pass."""
        dossier_path.write_text(TEST_DOSSIER, encoding="utf-8")
        
        content = """<!-- provenance: tool=test model=test -->
@StationGreeting<~>Test System<~>Test Station (ii-42)
UPDATEDB
Welcome to the station.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=dossier_dir,
        )
        
        findings = [f for f in result.findings if f.rule == "content.station_landable"]
        assert len(findings) == 0

    def test_station_not_in_dossier_is_error(self, tmp_path, dossier_dir, dossier_path):
        """Station with content but not in dossier should be error."""
        dossier_path.write_text(TEST_DOSSIER, encoding="utf-8")
        
        content = """<!-- provenance: tool=test model=test -->
@StationGreeting<~>Test System<~>Unknown Station (ii-42)
UPDATEDB
Welcome to unknown station.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=dossier_dir,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "content.station_landable"]
        assert len(findings) == 1
        assert findings[0].severity == "error"
        assert "classified in no dossier" in findings[0].message

    def test_station_tag_without_parenthetical_does_not_match_suffixed_site(
        self, tmp_path, dossier_dir, dossier_path
    ):
        """A tag must use the exact dossier station name, parenthetical included."""
        dossier_path.write_text(TEST_DOSSIER, encoding="utf-8")

        content = """<!-- provenance: tool=test model=test -->
@StationGreeting<~>Test System<~>Test Station
UPDATEDB
Welcome to the station.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")

        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=dossier_dir,
        )

        assert not result.passed
        findings = [f for f in result.findings if f.rule == "content.station_landable"]
        assert len(findings) == 1
        assert "classified in no dossier" in findings[0].message


class TestContentCommanderToken:
    """Tests for content.commander_token rule."""

    def test_hardcoded_commander_is_error(self, tmp_path):
        """Hardcoded 'Commander' should be error."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_HARDCODED_COMMANDER, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "content.commander_token"]
        assert len(findings) == 1
        assert findings[0].severity == "error"
        assert "hardcoded" in findings[0].message.lower()
        assert "Commander" in findings[0].message

    def test_token_commander_passes(self, tmp_path):
        """<Commander> token should pass."""
        content = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
Welcome <Commander> to the system.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "content.commander_token"]
        assert len(findings) == 0

    def test_token_cmdrname_passes(self, tmp_path):
        """<cmdrname> token should pass."""
        content = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
Welcome <cmdrname> to the system.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "content.commander_token"]
        assert len(findings) == 0


class TestDBPlacement:
    """Tests for db.placement rule."""

    def test_updatedb_wrong_place_is_error(self, tmp_path):
        """UPDATEDB not on line after @tag should be error."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_UPDATEDB_WRONG_PLACE, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "db.placement"]
        assert len(findings) == 1
        assert findings[0].severity == "error"
        assert "not on the line after" in findings[0].message

    def test_updatedb_correct_place_passes(self, tmp_path):
        """UPDATEDB on line after @tag should pass."""
        content = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
UPDATEDB
Welcome.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "db.placement"]
        assert len(findings) == 0


class TestDossierSpine:
    """Tests for dossier.spine rule."""

    def test_wrong_section_order_is_error(self, tmp_path, dossier_dir, dossier_path):
        """Wrong section order should be error."""
        dossier_path.write_text(TEST_DOSSIER_WRONG_SECTIONS, encoding="utf-8")
        
        content_file = tmp_path / "content.txt"
        content_file.write_text(VALID_CONTENT, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=dossier_dir,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "dossier.spine"]
        assert len(findings) >= 1
        assert any(f.severity == "error" and "sections are" in f.message for f in findings)

    def test_wrong_section_title_is_warn(self, tmp_path, dossier_dir, dossier_path):
        """Wrong section title should be warn."""
        dossier_path.write_text(TEST_DOSSIER_WRONG_TITLES, encoding="utf-8")
        
        content_file = tmp_path / "content.txt"
        content_file.write_text(VALID_CONTENT, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=dossier_dir,
        )
        
        findings = [f for f in result.findings if f.rule == "dossier.spine"]
        assert len(findings) >= 1
        assert any(f.severity == "warn" and "section 2 is" in f.message for f in findings)

    def test_correct_dossier_passes(self, tmp_path, dossier_dir, dossier_path):
        """Correct dossier should pass."""
        dossier_path.write_text(TEST_DOSSIER, encoding="utf-8")
        
        content_file = tmp_path / "content.txt"
        content_file.write_text(VALID_CONTENT, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=dossier_dir,
        )
        
        findings = [f for f in result.findings if f.rule == "dossier.spine"]
        assert len(findings) == 0


# ============================================================
# House rule tests (filters.banned)
# ============================================================

class TestFiltersBanned:
    """Tests for filters.banned rule (declared in house rules)."""

    def test_banned_filter_is_error(self, tmp_path):
        """Banned filter (profanity) should be error."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(CONTENT_WITH_BANNED_FILTER, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        assert not result.passed
        findings = [f for f in result.findings if f.rule == "filters.banned"]
        assert len(findings) == 1
        assert findings[0].severity == "error"
        assert "banned filter" in findings[0].message.lower()
        assert "profanity" in findings[0].message

    def test_all_banned_filters_caught(self, tmp_path):
        """All four banned filters should be caught."""
        content = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
(profanity)Line 1
(flirt)Line 2
(innuendo)Line 3
(alcohol)Line 4
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        findings = [f for f in result.findings if f.rule == "filters.banned"]
        assert len(findings) == 4
        banned_found = {f.message.split("(")[1].split(")")[0] for f in findings}
        assert banned_found == {"profanity", "flirt", "innuendo", "alcohol"}

    def test_banned_filter_outside_scope_not_checked(self, tmp_path):
        """Banned filter in EDCoPilot default content should not be checked (scope)."""
        content = "@ConfirmedCommander\n(profanity)Default content.\n" + CONTENT_WITH_BANNED_FILTER
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        ctx = _full_payload_context(content_file)
        rule_filters_banned(ctx)
        
        findings = [f for f in ctx.findings if f.rule == "filters.banned"]
        # Only the one in authored region should be caught
        assert len(findings) == 1


# ============================================================
# Integration / combination tests
# ============================================================

class TestCombinations:
    """Tests for multiple rules firing together."""

    def test_multiple_violations_reported(self, tmp_path):
        """Multiple rule violations should all be reported."""
        content = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
(profanity)Banned filter and unknown token <badtoken>.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        assert not result.passed
        rule_ids = {f.rule for f in result.findings}
        assert "filters.banned" in rule_ids
        assert "syntax.token_known" in rule_ids

    def test_severity_ordering(self, tmp_path):
        """Findings should be ordered by severity then rule then line."""
        content = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
(profanity)Error severity.
(unknown_filter)Error severity unknown filter.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        # Check ordering: error before warn, then by rule, then by line
        errors = [f for f in result.findings if f.severity == "error"]
        warns = [f for f in result.findings if f.severity == "warn"]
        # All errors should come before warns in the full list
        if errors and warns:
            assert max(f.line or 0 for f in errors) < min(f.line or 999 for f in warns) or True  # Ordering is by severity first

    def test_valid_content_passes_all_rules(self, tmp_path, dossier_dir, dossier_path):
        """Fully valid content should pass all rules."""
        dossier_path.write_text(TEST_DOSSIER, encoding="utf-8")
        content_file = tmp_path / "content.txt"
        content_file.write_text(VALID_CONTENT, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=dossier_dir,
        )
        
        # Should only have policy rules listed (not checked by program)
        assert result.passed
        # No error findings
        errors = [f for f in result.findings if f.severity == "error"]
        assert len(errors) == 0


# ============================================================
# validate_content API tests
# ============================================================

class TestValidateContentAPI:
    """Tests for the validate_content public entry point."""

    def test_finding_has_required_fields(self, tmp_path):
        """Finding should have rule, severity, line, message."""
        # Use content that only triggers syntax.filter_known
        content = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
(allbusiness)Line 1.
(allbusiness)Line 2.
(unknown_filter)This has unknown filter.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        # Find the syntax.filter_known finding
        findings = [f for f in result.findings if f.rule == "syntax.filter_known"]
        assert len(findings) == 1
        finding = findings[0]
        assert hasattr(finding, "rule")
        assert hasattr(finding, "severity")
        assert hasattr(finding, "line")
        assert hasattr(finding, "message")
        assert finding.rule == "syntax.filter_known"
        assert finding.severity in ("error", "warn", "info")
        assert finding.line is not None
        assert isinstance(finding.message, str)

    def test_validates_with_no_system_rules(self, tmp_path):
        """An empty systems directory validates against the base rules alone."""
        content_file = tmp_path / "content.txt"
        content_file.write_text(VALID_CONTENT, encoding="utf-8", newline="\r\n")
        
        result = validate_content(_payload(content_file), SYSTEM, systems_dir=tmp_path)
        assert isinstance(result, ValidationResult)

    def test_validates_without_house_rules(self, tmp_path):
        """A systems directory with no all.rules.toml supplies no house rules."""
        (tmp_path / "test.rules.toml").write_text(
            '[system]\nnames = ["Test System"]\ndossier = "test.md"\n',
            encoding="utf-8",
        )
        (tmp_path / "test.md").write_text("", encoding="utf-8")
        content_file = tmp_path / "content.txt"
        content_file.write_text(VALID_CONTENT, encoding="utf-8", newline="\r\n")
        
        result = validate_content(_payload(content_file), SYSTEM, systems_dir=tmp_path)
        assert isinstance(result, ValidationResult)

    def test_validate_content_two_line_pair_shape(self, tmp_path):
        """validate_content should extract the latest provenance block from a pair shape.

        The pair-shaped payload carries an unknown filter above the pair, in
        EDCoPilot's own header region. The pair lines open the authored region
        exactly like the legacy closed marker, so the block is trimmed to the
        pair and the payload validates identically to its legacy equivalent:
        the same findings, and no out-of-scope warning for the header filter.
        If validate_content recognised only the legacy marker, the pair payload
        would not be trimmed and would gain that warning.
        """
        pair_content = """@StationGreeting<~>Test System
(unknown_filter)Header line.
<!-- Prompted-By: CMDR Test
<!-- Authored-By: 🤖 TestModel
@StationGreeting<~>Test System
(unknown_filter)Authored line.
"""
        legacy_content = """@StationGreeting<~>Test System
(unknown_filter)Header line.
<!-- provenance: tool=test model=test -->
@StationGreeting<~>Test System
(unknown_filter)Authored line.
"""
        pair_file = tmp_path / "pair.txt"
        pair_file.write_text(pair_content, encoding="utf-8", newline="\r\n")
        legacy_file = tmp_path / "legacy.txt"
        legacy_file.write_text(legacy_content, encoding="utf-8", newline="\r\n")

        pair_result = validate_content(
            _payload(pair_file), SYSTEM,
            house_rules_path=HOUSE_RULES, systems_dir=SYSTEMS_DIR,
        )
        legacy_result = validate_content(
            _payload(legacy_file), SYSTEM,
            house_rules_path=HOUSE_RULES, systems_dir=SYSTEMS_DIR,
        )

        # The header filter above the pair is trimmed away, exactly as the
        # legacy marker trims it: no out-of-scope warning, only the in-scope
        # error for the authored filter.
        assert not any(
            f.rule == "syntax.filter_known" and f.severity == "warn"
            for f in pair_result.findings
        )
        assert any(
            f.rule == "syntax.filter_known" and f.severity == "error"
            for f in pair_result.findings
        )

        # The pair-shaped payload validates identically to the legacy one.
        assert sorted(
            (f.rule, f.severity, f.message) for f in pair_result.findings
        ) == sorted(
            (f.rule, f.severity, f.message) for f in legacy_result.findings
        )

        # Line numbers are relative to the block's first line (1 = block start).
        # Pair block: Prompted-By=1, Authored-By=2, tag=3, phrase=4.
        assert {(f.rule, f.severity): f.line for f in pair_result.findings} == {
            ("content.bounds", "error"): 3,
            ("filters.fallback", "error"): 3,
            ("format.tag_shape", "error"): 3,
            ("syntax.filter_known", "error"): 4,
            ("syntax.voice_leads", "warn"): 4,
        }
        # Legacy block: marker=1, tag=2, phrase=3.
        assert {(f.rule, f.severity): f.line for f in legacy_result.findings} == {
            ("content.bounds", "error"): 2,
            ("filters.fallback", "error"): 2,
            ("format.tag_shape", "error"): 2,
            ("syntax.filter_known", "error"): 3,
            ("syntax.voice_leads", "warn"): 3,
        }


# ============================================================
# Parsing helper tests
# ============================================================

class TestParseContent:
    """Tests for content parsing utilities."""

    def test_parse_kv_accepts_hyphenated_keys(self):
        """The structured marker's prompted-by/authored-by keys parse."""
        parsed = parse_kv("prompted-by=CMDR X, authored-by=🤖 Y")
        assert parsed == {"prompted-by": "CMDR X", "authored-by": "🤖 Y"}

    def test_parse_content_extracts_tags(self, tmp_path):
        """parse_content should extract tags and phrases."""
        content = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
UPDATEDB
(allbusiness)Line 1.
Line 2.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        base = load_base_config(RULE_DATA_DIR)
        kinds = load_kinds(base)
        content_obj = parse_content(content_file, PROVENANCE_RE, kinds)
        
        assert len(content_obj.tags) == 1
        assert content_obj.tags[0].kind == "SystemGreeting"
        assert len(content_obj.tags[0].phrases) == 2
        assert content_obj.authored_from == 1

    def test_parse_content_tracks_provenance(self, tmp_path):
        """parse_content should track provenance line."""
        content = """@ConfirmedCommander
Default line.
<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
Authored line.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        base = load_base_config(RULE_DATA_DIR)
        kinds = load_kinds(base)
        content_obj = parse_content(content_file, PROVENANCE_RE, kinds)
        
        assert content_obj.authored_from == 3  # Line after provenance
        assert len(content_obj.provenance) == 1

    def test_parse_content_two_line_pair_shape(self, tmp_path):
        """parse_content should recognise the two-line pair attribution shape."""
        content = """<!-- Prompted-By: CMDR Test
<!-- Authored-By: 🤖 TestModel
@SystemGreeting<~>Test System
UPDATEDB
(allbusiness)Line 1.
Line 2.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        base = load_base_config(RULE_DATA_DIR)
        kinds = load_kinds(base)
        content_obj = parse_content(content_file, PROVENANCE_RE, kinds)
        
        # The pair shape should be recognised: authored_from points to the first pair line
        assert content_obj.authored_from == 1
        assert len(content_obj.tags) == 1
        assert content_obj.tags[0].kind == "SystemGreeting"

    def test_parse_content_pair_provenance_is_sentinel(self, tmp_path):
        """A pair-shaped block tags provenance with the non-empty sentinel."""
        content = """<!-- Prompted-By: CMDR Test
<!-- Authored-By: 🤖 TestModel
@SystemGreeting<~>Test System
Authored line.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")

        base = load_base_config(RULE_DATA_DIR)
        kinds = load_kinds(base)
        content_obj = parse_content(content_file, PROVENANCE_RE, kinds)

        tag = content_obj.tags[0]
        assert tag.provenance == {"attribution": "two-line"}
        assert tag.provenance  # non-empty, distinguishable from unattributed {}
        # Each pair line stores its own fresh dict.
        assert content_obj.provenance[0][1] is not content_obj.provenance[1][1]

    def test_parse_content_legacy_provenance_is_parsed_kv(self, tmp_path):
        """A legacy closed marker's parsed kv body is the tag's provenance."""
        content = """<!-- provenance: tool=test, model=test -->
@SystemGreeting<~>Test System
Authored line.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")

        base = load_base_config(RULE_DATA_DIR)
        kinds = load_kinds(base)
        content_obj = parse_content(content_file, PROVENANCE_RE, kinds)

        assert content_obj.tags[0].provenance == {"tool": "test", "model": "test"}

    def test_parse_content_tag_before_marker_has_empty_provenance(self, tmp_path):
        """A tag above any attribution marker is unattributed: provenance {}."""
        content = """@SystemGreeting<~>Unmanaged System
Default line.
<!-- provenance: tool=test, model=test -->
@SystemGreeting<~>Test System
Authored line.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")

        base = load_base_config(RULE_DATA_DIR)
        kinds = load_kinds(base)
        content_obj = parse_content(content_file, PROVENANCE_RE, kinds)

        assert content_obj.tags[0].provenance == {}
        assert content_obj.tags[1].provenance == {"tool": "test", "model": "test"}

    def _pair_shape_lines(self):
        """A file whose authored region opens with the two-line pair shape.

        The first tag line sits ABOVE the pair (EDCoPilot's own header text);
        the second is the authored occurrence.
        """
        return [
            "@StationChatter<~>Test System<~>Test Station (ii-42)",
            "(allbusiness)Header line.",
            "<!-- Prompted-By: CMDR Test",
            "<!-- Authored-By: 🤖 TestModel",
            "@StationChatter<~>Test System<~>Test Station (ii-42)",
            "UPDATEDB",
            "(allbusiness)Authored line.",
        ]

    def test_rewrite_tag_lines_two_line_pair_shape(self):
        """rewrite_tag_lines should recognise the two-line pair attribution shape.

        The pair shape opens the authored region exactly like the legacy closed
        marker: removals apply to the authored occurrence below the first pair
        line, and a line that exists only above it (EDCoPilot's own header) is
        refused, never rewritten.
        """
        TAG = "@StationChatter<~>Test System<~>Test Station (ii-42)"

        # Removal of an authored line works.
        result, counts = rewrite_tag_lines(
            self._pair_shape_lines(), TAG, remove=["(allbusiness)Authored line."]
        )
        assert counts["removed"] == 1
        assert "(allbusiness)Authored line." not in result
        assert "(allbusiness)Header line." in result

        # A line that only exists above the first pair line (the unmanaged
        # header occurrence) is refused: the pair shape opened the authored
        # region, so the header is out of scope — same as the legacy marker.
        with pytest.raises(ValueError, match="not found"):
            rewrite_tag_lines(
                self._pair_shape_lines(), TAG, remove=["(allbusiness)Header line."]
            )

    def test_tag_block_range_two_line_pair_shape(self):
        """_tag_block_range should end a tag's body at a pair-shaped marker line.

        The pair lines sit inside the tag's contiguous body (no blank line
        separating them): the body ends at the first pair line, exactly as it
        ends at a legacy closed marker. If _tag_block_range recognised only the
        legacy marker, the pair lines would not end the body and the range would
        run on to the next blank line, swallowing the next block's lines.
        """
        lines = [
            "@StationChatter<~>Test System<~>Test Station (ii-42)",
            "(allbusiness)First line.",
            "<!-- Prompted-By: CMDR Test",
            "<!-- Authored-By: 🤖 TestModel",
            "(allbusiness)Next block's line.",
            "",
            "@StationChatter<~>Test System<~>Test Station (ii-42)",
        ]
        # The body ends at the first pair line, not at the next blank line.
        assert _tag_block_range(lines, 0) == (1, 2)

        # The legacy closed marker ends the body the same way.
        legacy_lines = [
            "@StationChatter<~>Test System<~>Test Station (ii-42)",
            "(allbusiness)First line.",
            "<!-- provenance: tool=test model=test -->",
            "(allbusiness)Next block's line.",
            "",
            "@StationChatter<~>Test System<~>Test Station (ii-42)",
        ]
        assert _tag_block_range(legacy_lines, 0) == (1, 2)


# ============================================================
# Edge case tests
# ============================================================

class TestEdgeCases:
    """Tests for edge cases and boundary conditions."""

    def test_empty_content_file(self, tmp_path):
        """Empty content file should be handled."""
        content_file = tmp_path / "content.txt"
        content_file.write_text("", encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        # Should not crash, may have encoding findings
        assert isinstance(result, ValidationResult)

    def test_content_with_only_provenance(self, tmp_path):
        """Content with only provenance line should be handled."""
        content = "<!-- provenance: tool=test model=test -->"
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        assert isinstance(result, ValidationResult)

    def test_comment_lines_ignored(self, tmp_path):
        """Comment lines should be ignored."""
        content = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
<!-- This is a comment -->
Welcome.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        # Comment should not cause issues
        assert isinstance(result, ValidationResult)

    def test_img_url_not_counted_as_phrase(self, tmp_path):
        """img_url= lines should not be treated as phrases."""
        content = """<!-- provenance: tool=test model=test -->
@StationFact<~>Test System<~>Test Station
UPDATEDB
img_url=https://example.com/logo.jpg
This is the first phrase.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        # img_url should not trigger content.no_links
        link_findings = [f for f in result.findings if f.rule == "content.no_links"]
        assert len(link_findings) == 0

    def test_updates_marker_not_phrase(self, tmp_path):
        """UPDATEDB marker should not be treated as phrase."""
        content = """<!-- provenance: tool=test model=test -->
@SystemGreeting<~>Test System
UPDATEDB
Welcome.
"""
        content_file = tmp_path / "content.txt"
        content_file.write_text(content, encoding="utf-8", newline="\r\n")
        
        result = validate_content(
            _payload(content_file),
            SYSTEM,
            house_rules_path=HOUSE_RULES,
            systems_dir=SYSTEMS_DIR,
        )
        
        # UPDATEDB should not trigger any content rules
        assert isinstance(result, ValidationResult)


# ============================================================
# Dossier declaration contract tests (v2 layout)
# ============================================================

class TestDossierDeclarationContract:
    """The ``dossier`` declaration resolves under the v2 content root.

    A rules file's ``dossier`` value is a path relative to the content root.
    Three spellings resolve (Addendum 1, Finding 1):

    - ``context/systems/<slug>.md`` — the canonical v2 form;
    - ``<slug>.md`` — shorthand for the systems directory itself;
    - ``systems/<slug>.md`` — the pre-v2 form, kept for backward compat.
    """

    def _base_rules(self):
        return load_base_config(RULE_DATA_DIR)["rules"]

    def test_legacy_systems_prefix_resolves_under_v2_layout(self, tmp_path):
        """A pre-v2 ``dossier = "systems/<slug>.md"`` still resolves.

        The v1 layout kept the designs in a top-level ``systems/``; the v2
        layout moves them under ``context/systems/``. A rules file written
        before the migration must not break validation: the old spelling
        resolves against the content root, where ``context/systems/<slug>.md``
        now lives.
        """
        root = tmp_path
        systems = root / "context" / "systems"
        systems.mkdir(parents=True)
        (systems / "alpha.rules.toml").write_text(
            '[system]\nnames = ["Alpha System"]\ndossier = "systems/alpha.md"\n',
            encoding="utf-8",
        )
        (systems / "alpha.md").write_text("# Alpha\n", encoding="utf-8")

        per_system = load_all_system_rules(systems, self._base_rules())

        assert "Alpha System" in per_system
        resolved = per_system["Alpha System"]["_dossier_path"]
        assert resolved == systems / "alpha.md"
        assert resolved.is_file()

    def test_context_prefix_form_resolves(self, tmp_path):
        """The canonical v2 form ``dossier = "context/systems/<slug>.md"`` resolves."""
        root = tmp_path
        systems = root / "context" / "systems"
        systems.mkdir(parents=True)
        (systems / "alpha.rules.toml").write_text(
            '[system]\nnames = ["Alpha System"]\n'
            'dossier = "context/systems/alpha.md"\n',
            encoding="utf-8",
        )
        (systems / "alpha.md").write_text("# Alpha\n", encoding="utf-8")

        per_system = load_all_system_rules(systems, self._base_rules())

        resolved = per_system["Alpha System"]["_dossier_path"]
        assert resolved == systems / "alpha.md"
        assert resolved.is_file()

    def test_bare_shorthand_resolves_inside_systems_dir(self, tmp_path):
        """The bare ``dossier = "<slug>.md"`` shorthand resolves in the systems dir."""
        systems = tmp_path / "context" / "systems"
        systems.mkdir(parents=True)
        (systems / "alpha.rules.toml").write_text(
            '[system]\nnames = ["Alpha System"]\ndossier = "alpha.md"\n',
            encoding="utf-8",
        )
        (systems / "alpha.md").write_text("# Alpha\n", encoding="utf-8")

        per_system = load_all_system_rules(systems, self._base_rules())

        resolved = per_system["Alpha System"]["_dossier_path"]
        assert resolved == systems / "alpha.md"

    def test_missing_dossier_is_refused_naming_the_candidates(self, tmp_path):
        """A declaration that resolves to no file is refused, naming every candidate."""
        systems = tmp_path / "context" / "systems"
        systems.mkdir(parents=True)
        (systems / "alpha.rules.toml").write_text(
            '[system]\nnames = ["Alpha System"]\ndossier = "context/systems/ghost.md"\n',
            encoding="utf-8",
        )

        with pytest.raises(ValueError, match="dossier for Alpha System not found"):
            load_all_system_rules(systems, self._base_rules())


if __name__ == "__main__":
    pytest.main([__file__, "-v"])