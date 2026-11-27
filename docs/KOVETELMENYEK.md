# Követelmények és bizonyítékok

A kapott kiírás megnevezi a 100 pontos értékelést. A részpontok a képen nem látszanak. Az alábbi **saját felkészülési pontozás** összesen 100 pont. Az oktató hivatalos rubrikája elsőbbséget élvez. A táblázat a védésen bemutatható bizonyítékokat rendeli a feladatokhoz.

| Követelmény | Saját súly | Hol látható? | Élő elfogadási feltétel |
|---|---:|---|---|
| Három együttműködő szolgáltatás | 15 | `web/`, `api/`, `db/` és az architektúraábra | Böngészőből mentett szavazat és visszaolvasható nyugta |
| Saját Dockerfile és image | 10 | Három Dockerfile és a telepítő build ciklusa | `docker image ls --filter 'reference=torespont-*'` kimenetében három saját image |
| Swarm és stack deploy | 15 | `stack.yml`, `scripts/deploy.sh` | `docker stack services torespont` listázza a szolgáltatásokat és a replikákat |
| Overlay és tartós tárolás | 15 | `front`, `data`, `votes:/data`, csomópont-címke | `docker network ls --filter driver=overlay`, `docker volume inspect torespont_votes`, azonos nyugta két DB-task után |
| Replikáció, skálázás, automatikus helyreállás | 20 | `scripts/experiment.py`, nyers JSON-minták | Háromról ötre skálázás, új task ugyanabban a slotban, visszaskálázás háromra |
| Nyilvános elérés | 10 | TryCloudflare vagy stabil hostnév | Mobilinternetről leadott szavazat és sikeres olvasás |
| GitHub-tároló, dokumentáció és beadási URL | 5 | README, workflow és előállított `evidence/BEADAS.md` | Nyilvános repó, ellenőrzött commit és a Swarm-nyugtát visszaadó URL |
| Működő bemutató és szóbeli védés | 10 | `docs/VEDES.md` és a saját mérés | Az oktató szavazata, az író konténer kiesése, a tárolási hibamodell magyarázata |
| **Összesen** | **100** | | |

## Ellenőrzési állapot a csomag készítésekor

A három komponens valódi helyi folyamatként futott. Az alkalmazásteszt 14 ellenőrzése sikerült. Egy szavazatkulccsal 24 kérés érkezett egy nyolcszálú kliensből. Egy kérés hozott létre rekordot, a többi ugyanazt a nyugtát kapta. Az író API leállítása után egy túlélő példány sikeresen olvasott. A tárolófolyamat kényszerített leállítása és újraindítása után is megmaradt az eredeti rekord. A mellékelt napló ezeket a méréseket rögzíti.

A `stack.yml` megfelelt a Docker CLI Compose 3.8 JSON-sémájának. A Docker-image-ek megépítése, a Swarm-kísérlet, a tényleges böngészős ellenőrzés és a nyilvános URL ellenőrzése Dockeres környezetben futtatandó. A saját eredményeket a mérőprogramok rögzítik. [Hivatalos 3.8-as séma](https://github.com/docker/cli/blob/master/cli/compose/schema/data/config_schema_v3.8.json)
