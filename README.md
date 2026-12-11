# Töréspont

A Töréspont egy Docker Swarm környezetben futó, háromrétegű szavazóalkalmazás, amely a szolgáltatások skálázhatóságát, automatikus helyreállítását és az adatok tartósságát vizsgálja. A rendszer a szavazat mentésekor egyedi nyugtát állít ki, amely az eredeti API-példány kiesése után másik példányon keresztül is visszaolvasható.

## Architektúra

```mermaid
flowchart TD
    B[Böngésző] -->|HTTPS| T[Cloudflare Tunnel]
    T -->|HTTP 8080| W[web · frontend]
    W -->|front overlay| VIP[api · virtuális IP]
    VIP --> A[API 1]
    VIP --> C[API 2]
    VIP --> E[API 3]
    A -->|data overlay| D[db · SQLite]
    C --> D
    E --> D
    D --> V[torespont_votes · helyi kötet]
```

| Szolgáltatás | Technológia | Funkció | Alap replikaszám |
|---|---|---|---:|
| `web` | Node.js | Statikus webes felület és HTTP-proxy | 1 |
| `api` | Python | Szavazatok ellenőrzése, mentése és visszaolvasása | 3 |
| `db` | SQLite, HTTP-interfész | Tranzakciós, tartós adattárolás | 1 |

Mindhárom szolgáltatás saját Docker image-et használ, és nem root felhasználóként fut. A frontend az API-t a `front` overlay hálózaton keresztül éri el. Az API és az adatbázis közötti kommunikáció a `data` overlay hálózaton zajlik. Az adatbázis nem rendelkezik publikált porttal; az alkalmazási műveletek hitelesítéséhez Docker Swarm secret szolgál. Az SQLite adatállomány a `torespont_votes` nevű helyi kötetben marad meg.

## Telepítés és futtatás

**Előfeltételek:** Docker Engine (Linux-konténerek), Docker CLI, Bash, Python 3.9+, curl, szabad 8080-as port. Windows környezetben Docker Desktop és WSL2 integráció szükséges. Az első image-build internetkapcsolatot igényel.

A projekt gyökérkönyvtárából:

```bash
bash scripts/deploy.sh
```

A telepítő szükség esetén inicializálja a Swarmot, konfigurálja a tárolócsomópontot és a secretet, elkészíti a három saját image-et, majd `docker stack deploy` segítségével telepíti a szolgáltatásokat.

Helyi elérés: <http://localhost:8080>

```bash
docker stack services torespont
docker service ps --no-trunc torespont_api
```

Nyilvános HTTPS-elérés Cloudflare Quick Tunnel segítségével:

```bash
cloudflared tunnel --url http://127.0.0.1:8080
```

A publikus URL dinamikusan jön létre, és a tunnel, valamint a helyi alkalmazás működéséig érhető el.

## Szavazatkezelés és idempotencia

A kliens az első kérés előtt UUIDv4 műveletazonosítót tárol. Az egyedi adatbáziskulcs és a tranzakció biztosítja, hogy azonos azonosítóval és azonos választással ismételt kérés ne hozzon létre újabb szavazatot. Az eredeti nyugta változatlanul visszaolvasható. Eltérő választás azonos kulccsal HTTP 409 választ eredményez. A nyugta az eredeti író API-task azonosítóját is tartalmazza.

## Tesztelés és kísérleti módszertan

```bash
python3 scripts/experiment.py
```

A mérőprogram a következő tulajdonságokat ellenőrzi:

- **Replikáció:** a Swarm-taskok és a HTTP-válaszokban megfigyelhető példányazonosítók összevetése.
- **Skálázás:** az API replikaszámának 3-ról 5-re növelése, majd visszaállítása 3-ra.
- **Automatikus helyreállás:** az eredeti írókonténer leállítása és a helyettesítő task megfigyelése, párhuzamos nyugtavisszaolvasással.
- **Tartós adattárolás:** az adatbázis-task cseréjét követően az eredeti nyugta mezőinek ellenőrzése.
- **Idempotencia:** az ismételt kérés eredményének és az eltérő tartalmú, azonos kulcsú kérés kezelésének ellenőrzése.

A friss nyugtával végrehajtott interaktív kísérlet parancsa: `python3 scripts/experiment.py --ask`.

A Swarm-mérések eredményei az `evidence/swarm-*.json` fájlokba kerülnek. A mérés során megfigyelt taskazonosítók, időadatok és HTTP-kérések eredményei a kísérlet reprodukálhatóságát szolgálják.

| Mutató | Értelmezés |
|---|---|
| `replacement_running_s` | A konténer leállításának kezdetétől a futó helyettesítő task észleléséig eltelt idő. |
| `replacement_observed_http_s` | A leállítás kezdetétől a helyettesítő task első megfigyelt HTTP-válaszáig eltelt idő. |
| `api_failure_window` | A helyreállás közben végzett teljes nyugtaolvasások eredményei és válaszideje. |

## Lokális ellenőrzés Docker nélkül

Python 3.9+ és Node.js 20+ környezetben:

```bash
python3 scripts/check.py
python3 scripts/local.py
```

A lokális teszt elkülönített adatbázissal fut. A fejlesztői indítás három API-példányt és körkörös proxyt használ, adatait a `.local/` könyvtárban tárolja. Ez nem helyettesíti a Swarm ütemezésének ellenőrzését.

## Üzemeltetés és korlátok

A stack leállítása: `docker stack rm torespont`. A névvel ellátott adattároló kötet megmarad. Az egycsomópontos referencia-architektúra az API-taskok kiesésével szembeni helyreállást vizsgálja, nem a teljes gép vagy lemez kiesését. A frontend és az adatbázis egy-egy replikával fut. A véges mérési eredményekből nem következik általános rendelkezésreállási garancia. A szavazás anonim technikai kísérlet; a műveletazonosító nem személyazonosító.

## Projektstruktúra

| Útvonal | Tartalom |
|---|---|
| `web/` | Frontend és HTTP-proxy |
| `api/` | Alkalmazási logika |
| `db/` | Adatbázis-szolgáltatás |
| `shared/` | Közös komponensek |
| `scripts/` | Telepítés, tesztelés és mérés |
| `docs/` | Kiegészítő műszaki dokumentáció |
| `.github/workflows/` | Automatizált ellenőrzések |
| `stack.yml` | Docker Swarm stack konfiguráció |

## Műszaki források

- [Docker Swarm – stack deployment](https://docs.docker.com/engine/swarm/stack-deploy/)
- [Docker – overlay networks](https://docs.docker.com/engine/network/drivers/overlay/)
- [Docker – volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker – secrets](https://docs.docker.com/engine/swarm/secrets/)
- [SQLite – UPSERT](https://www.sqlite.org/lang_upsert.html)
- [SQLite – WAL](https://www.sqlite.org/wal.html)
- [Cloudflare Quick Tunnels](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/)
