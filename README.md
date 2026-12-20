# Weeper League historia

Weeper Leaguen (Sleeper, keeper-liiga) historiasivu kausilta 2021–2026: sijoitukset, mestarit, kaikkien aikojen taulukko, onnimittari, ennätykset, keskinäiset ottelut ja joukkuekortit.

Sivu on yksi itsenäinen tiedosto, `index.html`, ja se näkyy GitHub Pagesissa osoitteessa https://watson23.github.io/weeper-league-history/

## Päivittäminen

- `build/sleeper-history.json` on liigan raakadata Sleeperistä (kaikki kaudet, viikkotulokset ja playoff-kaaviot).
- `build/compute.py` laskee siitä tilastot: `python3 build/compute.py build/sleeper-history.json stats-raw.json`
- `build/stats.json` on sivun käyttämä data: lasketut tilastot sekä joukkueiden logot ja joukkuekohtaiset nostot.
- `build/build.py` kokoaa sivun: `python3 build/build.py` kirjoittaa `index.html`-tiedoston pohjasta `build/template.html` ja datasta `build/stats.json`.
