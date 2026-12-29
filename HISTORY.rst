=======
History
=======

x.x.x (unreleased)
------------------

- New language: Korean (ko), with particle stripping and 하다/되다 suffix rules
- Unknown tokens are no longer lowercased for es, hy, lt, lv, pt and uk (proper nouns keep their case), only for bg and sk
- Rules and affix tables re-checked on UD: es leaves affix decomposition, imprecise en ``-ships`` and es ``-té`` rules removed
- Affix decomposition splits compounds in greedy mode only, now covers hbs, is, ro, sl and sv,
  and has re-tuned affix lengths for et, fi, hu and ru
- Hyphenated tokens keep their head (Mail-Clients -> Mail-Client), the joined-form lookup is removed
- Suffix rules also apply to hyphenated tokens (gramaticko-lexikálních -> gramaticko-lexikální)
- Tokenizer splits currency signs from single digits (5€ -> 5, €) (#197)
- German and Russian prefix lists removed (negligible accuracy impact), Ukrainian kept
- Correction lists fixed and extended for 26 languages, largest gains for is, gd and ru
- Correction lists and sentence starters only use CC BY, CC BY-SA, CC0 and public-domain treebanks, plus CC BY-NC-SA for grc and la (#191)
- Evaluation and mining move to UD 2.19
- Wiktionary refresh: ar and sq rebuilt (sq 0.71 -> 0.82), he, hbs, hu, hy, lv, mk, pl, ru and uk extended
- English inflection-table headers dropped from Wiktionary data (sq form -> Teuta, lv conjugation -> dzīt),
  31 keys in cs, cy, el, hu, is, la, lv, sl and sq
- Slovene dictionary: dot-below pitch marks folded like the others (agẹncija -> agencija)
- Persian adverbs in the correction list keep their tanwin (حتماً)
- Hebrew geresh and gershayim match ASCII quotes at lookup (דו״ח)
- Correction lists: et participles, nl compounds without underscore, English irregular verbs and street abbreviations,
  two-way swaps become identities (cs, cy, ga, hu, is, nl, sq, sv)
- Finnish compounds, numerals and place names with two inflected parts (Uudessakaupungissa -> Uusikaupunki) (#196, #198)
- Sentence-initial ALL-CAPS dictionary keys are no longer lowercased in ca, de, es, hy, lt, lv, pt and uk (BMW)
- Evaluation strips gold markers for ar, bg, et, la, nb, nl and nn (README: bg, nb, nn up, nl now includes compounds),
  keeping hyphens shown by the form (et, fi, nl)
- Language detection ranks several languages by dictionary lookup, with the full strategy only when no language wins
- A single language keeps the full strategy, in ``langdetect()`` and ``LanguageDetector``
- Token samplers keep two-letter words and single non-ASCII letters (à, в)
- Token sampling normalizes text to NFC first
- Token sampling drops the U+0300/U+0301 stress marks NFC leaves (столи́ца)
- Token sampling keeps combining marks inside words (hi, ml)
- Detection accuracy on UD sentences across all 55 languages: 94.5 -> 97.2% (dev) and 93.1 -> 96.9% (test), about 2x faster
- ``main_language()`` returns ``"unk"`` when no word is recognized, also for a single language
- Galician function words added to the dictionary (568 adverbs, pronouns, determiners and conjunctions)
- Default and trie dictionary factories cache 32 languages instead of 8
- Breaking: ``fallback_lemmatization_strategy`` replaced by ``fallback``, a plain ``(token, lang) -> str`` callable,
  and the ``simplemma.strategies.fallback`` subpackage is removed
- Breaking: ``ApostropheBoundaryStrategy`` removed, folded into ``DefaultStrategy``
- Breaking: ``LanguageDetector`` without a strategy scores several languages by dictionary lookup
  in ``proportion_in_each_language()``, pass ``lemmatization_strategy=DefaultStrategy()`` for the previous scores
- Breaking: ``greedy`` on ``langdetect()`` has no effect and is deprecated
- Breaking: ``RELAXED_SPLIT_INPUT`` removed, ``RelaxedMostCommonTokenSampler`` splits text like the default sampler (no digits or hyphens)
- Breaking: custom ``TokenSampler`` implementations must return NFC tokens,
  the detector no longer normalizes them
- Breaking: the ``defaultprefixes`` module is merged into ``prefix_decomposition``


2.0.0
-----

- New languages: Arabic (ar), Ancient Greek (grc), Hebrew (he) and Malayalam (ml) (#180)
- All dictionaries rebuilt from fresh sources with reviewed correction lists: improved accuracy for many languages (#178, #180, #184)
- New front-coded dictionary format shrinks the shipped data from 67 MB to 19 MB
- More accurate rules covering more languages (#175)
- Better affix handling: new clitic and apostrophe strategies, simpler greedy search, updated prefixes (#176)
- New morpheme decomposition strategy, used for Tagalog and Indonesian (#180)
- Faster, more precise tokenizer, and new split_sentences() function for sentence splitting (#177, #182)
- Lower memory usage: shared dictionary cache and new low_memory flag (#178, #181)
- Language detector fixes (#172)
- Breaking: dictionaries use a new format, ``.plzma`` files from 1.x cannot be read


1.2.0
-----

- Add support for Esperanto @axel584 (#167)
- Update setup and docs, modernize code (#168, #169)
- Security: fix arbitrary file write during tarfile extraction in training (#165)
- Maintenance: fix file opening in ``training/download-eval-data.py`` (#164)
- Breaking: rename the ``trie_directory_factory`` module to
  ``trie_dictionary_factory``


1.1.2
-----

- Fix cyclic import by @juanjoDiaz (#148)
- Fix language detector proportion_in_each_language results by @juanjoDiaz (#150)
- Init: use explicit re-exports (#151)
- Fix data written by dictionary pickler by @Dunedan (#156)
- Add demo rules for Latvian and Estonian (#154, #157)
- Remove deprecated langdetect submodule (#160)
- Test: remove dummy pickled data (#161)
- Language data: upgrade pickle to v5 (#162)


1.1.1
-----

- Fix `ModuleNotFoundError` and test optional dependencies (#142)
- Simplify code and add missing type annotations (#144)


1.1.0
-----

- Add a memory-efficient dictionary factory backed by MARISA-tries
  by @Dunedan (#133)
- Drop support for Python 3.6 & 3.7 by @Dunedan (#134)
- Update setup files (#138)


1.0.0
-----

Extensive refactoring by @juanjoDiaz:
- Series of modular classes
- Different lemmatization strategies available
- Customization of dictionary loading and handling (`DictionaryFactory`)
- `LanguageDetector` class with extended options
- See readme and [detailed documentation](https://adbar.github.io/simplemma/)

Breaking changes:
- The `extensive` argument is now `greedy`
- The `langdetect` submodule is now `language_detector`
`from simplemma.langdetect import ...` → `from simplemma.language_detector import ...`

Fixes and improvements:
- `is_known()` function now restored to its state in v0.9.0 (full dictionary)
- More languages and better rules (with @juanjoDiaz)
- Use binary strings in dictionaries to save memory
- Dictionary sort before compression by @1over137

Documentation:
- Classes and general doc pages by @juanjoDiaz 
- Section on classes in the readme by @osma


0.9.1
-----

* smaller language data footprint with smallest possible impact on performance, using a combination of rules, upper limit on word length, and better data cleaning (#31)
* unsupervised approach to affixes activated by default for some languages
* reviewed rules for English and German (less greedy)
* added rules for Dutch, Finnish, Polish and Russian
* improved Russian and Ukrainian language data (#3)
* improved tokenizer


0.9.0
-----

* smaller data files (especially for fi, la, pl, pt, sk & tr, #19)
* added support for Asturian (``ast``, #20)
* bug fixes (#18, #26)


0.8.2
-----

* languages added: Albanian, Hindi, Icelandic, Malay, Middle English, Northern Sámi, Nynorsk, Serbo-Croatian, Swahili, Tagalog
* fix for slow language detection introduced in 0.7.0


0.8.1
-----

* better rules for English and German
* inconsistencies fixed for cy, de, en, ga, sv (#16)
* docs: added language detection and citation info


0.8.0
-----

* code fully type checked, optional pre-compilation with ``mypyc``
* fixes: logging error (#11), input type (#12)
* code style: `black <https://github.com/psf/black>`_


0.7.0
-----

* **breaking change**: language data pre-loading now occurs internally, language codes are now directly provided in ``lemmatize()`` call, e.g. ``simplemma.lemmatize("test", lang="en")``
* faster lemmatization, result cache
* sentence-aware ``text_lemmatizer()``
* optional iterators for tokenization and lemmatization


0.6.0
-----

* improved language models
* improved tokenizer
* maintenance and code efficiency
* added basic language detection (undocumented)


0.5.0
-----

* faster, more efficient code
* dropped support for Python 3.5


0.4.0
-----

* new languages: Armenian, Greek, Macedonian, Norwegian (Bokmål), and Polish
* language data reviewed for: Dutch, Finnish, German, Hungarian, Latin, Russian, and Swedish
* Urdu removed of language list due to issues with the data
* add support for Python 3.10 and drop support for Python 3.4
* improved decomposition and tokenization algorithms


0.3.0
-----

* improved models and disambiguation
* improved tokenization
* extended rules for German


0.2.2
-----

* Work on decomposition rules
* Reviewed language data
* Cleaner code


0.2.1
-----

* Better decomposition into subwords by greedy algorithm
* First benchmarks and data-based corrections: German, French, English, Spanish


0.2.0
-----

* Languages added: Danish, Dutch, Finnish, Georgian, Indonesian, Latin, Latvian, Lithuanian, Luxembourgish, Turkish, Urdu
* Improved word pair coverage
* Tokenization functions added
* Limit greediness and range of potential candidates


0.1.0
-----

* First release on PyPI
