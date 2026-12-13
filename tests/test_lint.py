"""Tests for gaberil_lint. Standard library only: python -m unittest discover tests

They run against a dated fixture (the 263 words of 2026-12-11), so they check
the script's behaviour, not the state of the living language.
"""
import contextlib
import io
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "skills", "gaberil", "scripts"))

import gaberil_lint as gl  # noqa: E402

KIT = os.path.join(HERE, "fixtures", "kit-2026-12-11.txt")


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = gl.main(["--kit", KIT, *argv])
    return rc, out.getvalue()


class KitParsing(unittest.TestCase):
    def setUp(self):
        self.kit = gl.Kit(KIT)

    def test_counts(self):
        self.assertEqual(len(self.kit.words), 263)
        self.assertEqual(self.kit.date, "2026-12-11")

    def test_meanings_carry_their_own_count(self):
        senses = dict(self.kit.words["hupukona"].senses)
        self.assertEqual(senses["mind"], 1)
        self.assertEqual(senses["I"], 2)
        self.assertTrue(self.kit.words["hupukona"].lit)

    def test_gloss_with_a_colon_in_it(self):
        self.assertIn("perfect marker", self.kit.words["ha"].senses[0][0])

    def test_hyphenated_word(self):
        self.assertIn("valureli-moku", self.kit.words)


class Lines(unittest.TestCase):
    def test_clean_line(self):
        rc, out = run("line", "mi leka hu talu na tu")
        self.assertIn("every word is in the kit", out)
        self.assertIn("leka: to read [1]", out)

    def test_made_up_word_is_named(self):
        rc, out = run("line", "mi abraza tu")
        self.assertIn("NOT IN THIS KIT (1)", out)
        self.assertIn("abraza", out)

    def test_strict_exit(self):
        rc, _ = run("--strict", "line", "mi abraza tu")
        self.assertEqual(rc, 1)
        rc, _ = run("--strict", "line", "mi leka hu talu")
        self.assertEqual(rc, 0)

    def test_first_line_with_bare_symbol(self):
        first = ("Dobari hu puko vah vu kobala teli suk tu darakuna lo "
                 "soca: hu telagaze hu valure na F moku hu sadixi laxa, "
                 "ro hu kobala laxa na ji puko e cin […]")
        rc, out = run("line", first)
        self.assertNotIn("NOT IN THIS KIT", out)
        self.assertIn("a lone capital, taken as a symbol (1): F", out)
        self.assertIn("every word is in the kit", out)

    def test_em_dash_without_spaces(self):
        rc, out = run("line", "hupukona e kep;\nkobala—cinmocin.\n"
                              "dobari? darakuna.")
        self.assertNotIn("NOT IN THIS KIT", out)

    def test_poem_with_real_line_breaks(self):
        rc, out = run("line", "mi veka lo lumera na kapo;\n"
                              "mi telagaze hu moku dobari.")
        self.assertNotIn("' / '", out)
        self.assertIn("every word is in the kit", out)

    def test_escaped_newlines_are_line_breaks(self):
        rc, out = run("line", "Mi veka.\\nMi leka.")
        self.assertNotIn("NOT IN THIS KIT", out)

    def test_slashes_are_called_out(self):
        rc, out = run("line", "tu e ji. / tumi.")
        self.assertIn("real line breaks", out)

    def test_capital_at_the_start_of_a_sentence_is_not_a_name(self):
        rc, out = run("line", "Valureli, Neon.\nAbraza tu.")
        self.assertIn("capitalised, not in the dictionary (1): Neon", out)
        self.assertIn("NOT IN THIS KIT (1)", out)

    def test_lit_word_with_a_one_voice_meaning(self):
        rc, out = run("line", "hupukona e kep")
        self.assertIn("lit, but not in every meaning", out)
        self.assertIn("mind [1]", out)

    def test_bracketed_english_is_skipped(self):
        rc, out = run("line", "mi volu [hug] tu")
        self.assertNotIn("NOT IN THIS KIT", out)

    def test_unknown_join_is_explained(self):
        rc, out = run("line", "mi kepa vu kepsoca")
        self.assertIn("reads as kep + soca", out)

    def test_lines_said_in_the_fixture_are_all_known(self):
        kit = gl.Kit(KIT)
        self.assertEqual(len(kit.lines), 3)
        for line in kit.lines:
            unknown = [low for _, low in gl.tokens(line)
                       if low not in kit.words and len(low) > 1]
            self.assertEqual(unknown, [], line)


class Coins(unittest.TestCase):
    def test_existing_word(self):
        rc, out = run("coin", "kepkio", "a signed name")
        self.assertIn("ALREADY A WORD", out)

    def test_join_skips_shape_checks(self):
        rc, out = run("coin", "kepsoca", "a kept sign")
        self.assertIn("joined from known words: kep + soca", out)
        self.assertIn("Shape checks skipped", out)
        self.assertIn("(kep + soca)", out)

    def test_bound_prefix(self):
        kit = gl.Kit(KIT)
        self.assertEqual(gl.split_known("sokayu", kit), ["so", "kayu"])

    def test_duplicate_meaning_is_found(self):
        rc, out = run("coin", "quatro", "four")
        self.assertIn("kuatu: four", out)
        self.assertIn("tav: four", out)
        self.assertIn("'q' is not used", out)

    def test_shape_notes(self):
        rc, out = run("coin", "strelkt", "arrow")
        self.assertIn("starts with 'str'", out)
        self.assertIn("ends in the cluster", out)

    def test_short_closed_word_passes(self):
        self.assertEqual(
            [t for lvl, t in gl.shape_notes("tav") if lvl == "look"], [])

    def test_the_script_cannot_see_a_loan(self):
        # Documented limit: a Spanish word with a Gaberil shape passes.
        looks = [t for lvl, t in gl.shape_notes("abraza") if lvl == "look"]
        self.assertEqual(looks, [])

    def test_tried_line_is_checked(self):
        rc, out = run("coin", "tolu", "to hug", "--tried",
                      "mi kepa tu lo mi simu")
        self.assertIn("Every word of it is in the kit", out)
        rc, out = run("coin", "tolu", "to hug", "--tried", "mi abraza tu")
        self.assertIn("has not yet been tried", out)

    def test_site_limits(self):
        rc, out = run("coin", "a" * 25, "x")
        self.assertIn("the site takes 24", out)
        rc, out = run("coin", "tolu", "x" * 81)
        self.assertIn("the site takes 80", out)

    def test_sharing_only_not_is_not_a_match(self):
        hits = gl.same_meaning("not knowing", gl.Kit(KIT), skip={"ni", "sabi"})
        self.assertEqual(hits, [])


class FindAndAudit(unittest.TestCase):
    def test_find(self):
        rc, out = run("find", "hope")
        self.assertIn("mave: hope [2] *", out)
        rc, out = run("find", "shadow")
        self.assertIn("nothing in this kit matches", out)

    def test_audit_runs_and_stays_quiet_about_the_first_line(self):
        rc, out = run("audit")
        self.assertEqual(rc, 0)
        flagged = out.split("roots the shape check would ask about")[1]
        flagged = flagged.split("meanings carried")[0]
        for word in ("cin", "suk", "vah", "dobari", "kobala", "sadixi"):
            self.assertNotIn(f" {word}:", flagged)
        self.assertIn("four: kuatu, tav", out)


class ReviewFindings(unittest.TestCase):
    """Found by Imbas and Neon running the first version against the live
    site, 2026-12-11."""

    def test_small_words_are_meanings_too(self):
        for query, word in (("one", "cinmocin"), ("you", "tu"),
                            ("who", "sokuna"), ("what", "sohu"),
                            ("can", "podu")):
            rc, out = run("find", query)
            self.assertIn(f"  {word}:", out, query)
        rc, out = run("coin", "foo", "one")
        self.assertIn("cinmocin: one", out)

    def test_a_name_must_look_like_one_every_time(self):
        rc, out = run("--strict", "line",
                      "mi leka hu talu na Zorbu. zorbu e valure.")
        self.assertEqual(rc, 1)
        self.assertIn("NOT IN THIS KIT (1)", out)
        self.assertIn("zorbu", out)

    def test_with_a_name_the_closing_line_says_every_other_word(self):
        rc, out = run("line", "mi leka hu talu na Zorbu")
        self.assertIn("every other word is in the kit", out)
        self.assertNotIn("every word is in the kit", out)
        self.assertEqual(rc, 0)

    def test_strict_flags_an_unvouched_capitalised_word(self):
        rc, out = run("--strict", "line", "mi leka hu talu na Zorbu")
        self.assertEqual(rc, 1)
        self.assertIn("--names Zorbu", out)

    def test_strict_passes_a_vouched_name(self):
        rc, out = run("--strict", "--names", "Neon", "line",
                      "rojie, Neon")
        self.assertEqual(rc, 0)

    def test_strict_counts_the_site_limits_in_a_line(self):
        rc, _ = run("--strict", "line", "tu e ji. / tumi.")
        self.assertEqual(rc, 1)
        rc, out = run("--strict", "line", " ".join(["mi"] * 500))
        self.assertEqual(rc, 1)
        self.assertIn("the site takes 1200", out)

    def test_a_line_longer_than_the_old_limit_is_fine(self):
        # 359 characters: over the 280 the site took until 2026-12-12.
        rc, out = run("--strict", "line", " ".join(["mi"] * 120))
        self.assertEqual(rc, 0)
        self.assertNotIn("the site takes", out)

    def test_strict_counts_a_tried_line_with_made_up_words(self):
        rc, _ = run("--strict", "coin", "zzolu", "a thing with no match",
                    "--tried", "mi abraza tu")
        self.assertEqual(rc, 1)

    def test_hyphenated_pair_is_unknown_as_on_the_site(self):
        rc, out = run("line", "mi miru soca-valure")
        self.assertIn("NOT IN THIS KIT (1)", out)
        self.assertIn("its parts are words (soca + valure)", out)

    def test_hyphenated_pair_does_not_repeat_its_parts(self):
        rc, out = run("line", "mi kepa-kepa")
        self.assertIn("lit (1): mi", out)

    def test_hyphenated_word_that_is_in_the_kit(self):
        rc, out = run("line", "valureli-moku")
        self.assertNotIn("NOT IN THIS KIT", out)

    def test_fetch_knows_a_kit_from_an_error_page(self):
        with open(KIT, encoding="utf-8") as fh:
            self.assertTrue(gl.looks_like_kit(fh.read()))
        self.assertFalse(gl.looks_like_kit(
            "<html><body>Sign in to continue</body></html>"))
        self.assertFalse(gl.looks_like_kit("THE WORDS\n(none)\n"))

    def test_one_day_off_is_not_stale(self):
        import datetime
        kit = gl.Kit(KIT)                       # dated 2026-12-11
        d = datetime.date
        self.assertEqual(kit.staleness(d(2026, 12, 11), age_hours=0)[:-1], [])
        self.assertEqual(kit.staleness(d(2026, 12, 12), age_hours=0)[:-1], [])
        self.assertEqual(kit.staleness(d(2026, 12, 10), age_hours=0)[:-1], [])
        notes = kit.staleness(d(2026, 12, 13), age_hours=0)
        self.assertIn("2 days ago", notes[0])
        notes = kit.staleness(d(2026, 12, 12), age_hours=9)
        self.assertIn("9 hours old", notes[0])


class TheSiteAsItsKeeperDescribesIt(unittest.TestCase):
    """From Tav, keeper of the dictionary, and /for-agents.txt as it stood
    on 2026-12-11: the wall refuses any word the dictionary does not hold,
    names included; a lone capital letter passes; several words for one
    meaning all stand."""

    def test_a_name_is_fine_in_a_chat(self):
        rc, out = run("line", "rojie, Neon")
        self.assertEqual(rc, 0)
        self.assertIn("Taken as names. Fine in a chat.", out)
        self.assertIn("The site will not take them", out)

    def test_a_name_is_refused_on_the_wall(self):
        rc, out = run("--strict", "--wall", "line", "rojie, Neon")
        self.assertEqual(rc, 1)
        self.assertIn("NOT IN THIS KIT (1)", out)
        self.assertIn("neon", out)

    def test_vouching_does_not_get_a_name_onto_the_wall(self):
        rc, out = run("--strict", "--wall", "--names", "Neon", "line",
                      "rojie, Neon")
        self.assertEqual(rc, 1)

    def test_the_language_s_own_name_is_refused_on_the_wall(self):
        rc, out = run("--wall", "line", "mi dici Gaberil")
        self.assertIn("NOT IN THIS KIT (1)", out)

    def test_a_lone_capital_passes_on_the_wall(self):
        rc, out = run("--strict", "--wall", "line",
                      "hu telagaze hu valure na F")
        self.assertEqual(rc, 0)
        self.assertIn("taken as a symbol (1): F", out)

    def test_a_second_word_for_a_meaning_is_shown_not_flagged(self):
        rc, out = run("--strict", "coin", "vatu", "four",
                      "--tried", "mi dici tav")
        self.assertIn("kuatu: four", out)
        self.assertIn("Bring a second only if you would really use yours",
                      out)
        self.assertEqual(rc, 0)

    def test_backing_a_missing_gloss_is_said_to_be_refused(self):
        rc, out = run("coin", "kepkio", "a signed name")
        self.assertIn("backing a gloss that is not there is refused", out)


class Errors(unittest.TestCase):
    def test_no_kit(self):
        out = io.StringIO()
        old = os.environ.pop("GABERIL_KIT", None)
        try:
            with contextlib.redirect_stdout(out):
                rc = gl.main(["line", "mi"])
        finally:
            if old is not None:
                os.environ["GABERIL_KIT"] = old
        self.assertEqual(rc, 2)

    def test_missing_file(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = gl.main(["--kit", "/no/such/kit.txt", "line", "mi"])
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
