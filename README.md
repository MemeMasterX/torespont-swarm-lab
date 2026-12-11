# Töréspont

**Túléli a szavazat annak az API-példánynak a kiesését, amelyik elmentette?** A közönség telefonon szavaz, és nyugtát kap. Az előadó leállítja a nyugtában szereplő írókonténert. A böngésző ugyanazzal az azonosítóval kérheti vissza a rekordot egy másik példánytól.

## Első indítás

Kell egy dedikált bemutatógép futó Docker Engine-nel, Linux-konténerekkel, Docker CLI-vel, Bash-sel, Python 3.9+ környezettel és curl-lel. Az első image-építéshez el kell érni a Docker Hubot. Windows alatt WSL2-ből, a Linux-konténereket futtató Docker Desktop integrációjával használd. A parancsokat a projekt gyökerében futtasd. A 8080-as port legyen szabad.

```bash
bash scripts/deploy.sh
```

Nyisd meg a **http://localhost:8080** címet. A telepítő szükség esetén inicializálja az egycsomópontos Swarmot, címkézi az adatot tároló csomópontot, létrehozza a belső titkot, megépíti a három saját image-et és meghívja a `docker stack deploy` parancsot. Az image-ek a forrás tartalmából képzett taget kapnak. Az újratelepítés megtartja a szavazatokat.

| Teendő | Parancs |
|---|---|
| Szolgáltatások és replikaállapot | `docker stack services torespont` |
| Publikus cím a bemutató idejére, második terminálban | `cloudflared tunnel --url http://127.0.0.1:8080` |
| Élő próba a tanár friss nyugtájával | `python3 scripts/experiment.py --ask` |
| Teljes próba saját mérési szavazattal | `python3 scripts/experiment.py` |
| Feladatok előélete és csereazonosítók | `docker service ps --no-trunc torespont_api` |
| Utolsó futás eredménye | `evidence/swarm-*.json` a mérés után |

A nyilvános cím a **cloudflared** kimenetében jelenik meg. Nyisd meg mobilinternetről is, majd hagyd futni a tunnelt és a Docker-gépet. A friss nyugtát azon a címen megnyitott oldalon hozd létre, amelyről később visszaolvasod. A böngésző azonosítója webhelyenként külön tárolódik. [Közzététel és beadás](docs/BEADAS.md)

## Architektúra

```mermaid
flowchart TD
    B["Böngésző"] -->|HTTPS| T["TryCloudflare"]
    T -->|HTTP 8080| W["web · frontend"]
    W -->|front overlay| VIP["api · virtuális IP"]
    VIP --> A["API 1"]
    VIP --> C["API 2"]
    VIP --> E["API 3"]
    A -->|data overlay| D["db · SQLite"]
    C --> D
    E --> D
    D --> V["torespont_votes · helyi kötet"]
```

| Szolgáltatás | Saját image és feladat | Elérés és állapot |
|---|---|---|
| `web` | Node.js statikus frontend és HTTP-proxy. A böngésző azonos eredetről beszél az API-val. | Egy publikált port. A kérésekhez a proxy friss TCP-kapcsolatot nyit az API virtuális IP-jére. |
| `api` | Python alkalmazásszerver. Ellenőrzi a szavazatot, és az író teljes taskazonosítóját hozzáadja a mentéshez. | Alaphelyzetben 3 állapotmentes replika, a kísérletben 5. Tagja mindkét overlaynek. |
| `db` | Önálló adatbázis-szolgáltatás szűk HTTP-interfésszel. Csak ez a folyamat nyitja meg az SQLite-fájlt. | Egy replika, belső overlay, publikált port nélkül. A címkézett csomóponton csatolja a `/data` kötetet. |

A `web` nem tagja az adathálózatnak. Az adatbázis az alkalmazási műveletekhez megköveteli a Swarm secretben átadott szolgáltatáskulcsot. Mindhárom konténer nem root felhasználóként fut. Az API egészségpróbája a saját folyamatát ellenőrzi. Az adatbázishiba az adatot igénylő végpontokon külön látszik, így nem okozza az összes API felesleges újraindítását.

## Mit lehet bizonyítani?

1. **Ismételt kérés.** A böngésző még az első küldés előtt eltárolja a választ és az UUIDv4 kulcsot. Az elsődleges kulcs és az egyetlen tranzakció miatt azonos kulcs és válasz esetén az eredeti író, időbélyeg és szavazat tér vissza. Egyidejű újraküldéskor is csak egy rekord jöhet létre. Más választ ugyanazzal a kulccsal a szerver 409-cel utasít el.
2. **Skálázás.** A mérőprogram összeveti a Swarm által futóként jelzett feladatokat a weben ténylegesen válaszoló azonosítókkal. Három, majd öt külön taskot kell látnia.
3. **Helyreállás.** A program kikeresi a nyugta írójának konténerét, leállítja, és megfigyeli a Swarm által ugyanabba a slotba indított új taskot. Közben külön kliens olvassa a teljes nyugtát. A bizonyíték a régi és új ID, a slot, a két megfigyelési idő, valamint a sikeres és hibás kérések száma.
4. **Tartósság.** A mérés kicseréli az adatbázis-taskot is, majd az eredeti nyugta valamennyi mezőjét újra ellenőrzi. A névvel ellátott helyi kötet és a csomópont-címke tartja helyben az adatot. Az API-k száma végül visszaáll háromra.

Az összesítés a teljes, tartós bemutató-adatbázist mutatja. A próbák által leadott szavazatok is beleszámítanak. Ez anonim technikai kísérlet. A kulcs egy műveletet azonosít, személyazonosságot nem igazol.

## Mérések értelmezése

| Mutató | Mit tartalmaz? |
|---|---|
| Webes műszerfal | Az adott böngésző utolsó 60 `/api/probe` kérése. A hálózat és a frontend is része a válaszidőnek. Az API-próba adatbázist nem olvas. |
| Válaszoló példány | Az ablakban megfigyelt egyedi taskazonosítók száma. Egy frissen leállt példány az ablakból való kiesésig látható maradhat. |
| `replacement_running_s` | A `docker kill` indításától addig, amíg a mintavételező futóként észleli a cserefeladatot. |
| `replacement_observed_http_s` | Ugyanattól a kezdettől az új task első megfigyelt HTTP-válaszáig. A két idő különbsége a megfigyelések különbsége, és tartalmazza a lekérdezési intervallumot is. |
| `api_failure_window` | A weben keresztül visszaolvasott teljes nyugták eredménye az API-csere idején. A kliens két olvasás között 0,2 másodpercet vár. A p95 a sikeres olvasások rendezett idejének felfelé kerekített 95. percentilise. A nyers minták is megmaradnak. |

Véges mintából idézd a darabszámot és az időablakot. Egyetlen hibamentes futásból nem lehet általános rendelkezésre állási garanciát számolni. A frontendet és az adatbázist a referencia-összeállítás egy példányban futtatja. A teljes gép vagy a lemez elvesztését a helyi kötet nem fedi le.

## Fejlesztői próba Docker nélkül

Python 3.9+ és Node.js 20+ szükséges. Az alkalmazás kizárólag ezek standard könyvtárait használja.

```bash
python3 scripts/check.py
python3 scripts/local.py
```

Az első parancs elkülönített ideiglenes adatbázissal tesztel. A második helyi folyamatként futtatja ugyanazokat a komponenseket, három API-val és körkörös proxyval, és a `.local/` mappában őrzi az adatot. A `Ctrl+C` leállítja őket. Ez jó próba az előadáshoz. A Swarm ütemezését a Dockeres futás méri. Külön porthoz használható például a `--port 8081`.

## Anyagok a védéshez

- [Nyomtatható előadói lap](docs/Vedesi_lap.pdf)
- [Nyolcperces bemutató és várható kérdések](docs/VEDES.md)
- [Közzététel, GitHub és beadási adatlap](docs/BEADAS.md)
- [Követelmények és 100 pontos önellenőrzés](docs/KOVETELMENYEK.md)
- [Tényleges helyi futás naplója](docs/helyi-proba.txt)
- [Ismételhető GitHub Actions-folyamat](.github/workflows/swarm.yml)

## Hibaelhárítás

| Tünet | Ellenőrzés |
|---|---|
| Több interfész miatt nem indul a Swarm | A gép helyes IP-címével futtasd újra: `ADVERTISE_ADDR=192.0.2.10 bash scripts/deploy.sh`. A példacímet cseréld a gép valódi címére. |
| A stack egy szolgáltatása nem indul | `docker stack ps --no-trunc torespont`, majd `docker service logs --tail 40 torespont_db`. Nézd meg az image-eket és a tárolócsomópont címkéjét. |
| A publikus cím 502-t ad | Ugyanazon a gépen, ahol a cloudflared fut, nyisd meg a `http://127.0.0.1:8080/api/state` címet. Ellenőrizd, hogy a tunnel folyamat még fut. |
| A kiválasztott nyugta írója már lecserélődött | Indíts új mérési szavazatot a `python3 scripts/experiment.py` paranccsal, vagy kérj egy friss nyugtát másik böngészőprofilból. |
| A helyreállási próbát megszakították | Nézd meg az aktuális állapotot, és szükség esetén állítsd vissza a kívánt példányszámot: `docker service scale torespont_api=3`. Egyidejűleg egy kísérlet fusson. |

Bemutató után a saját stack leállítható a `docker stack rm torespont` paranccsal. A helyi kötet megmarad. A projekt nem törli automatikusan a szavazatokat, és nem lépteti ki a gépet a Swarmból.

## Műszaki források

[Stack telepítése](https://docs.docker.com/engine/swarm/stack-deploy/) · [Swarm hálózatok](https://docs.docker.com/engine/swarm/networking/) · [Taskok életciklusa](https://docs.docker.com/engine/swarm/how-swarm-mode-works/swarm-task-states/) · [Helyi kötetek](https://docs.docker.com/engine/storage/volumes/) · [Swarm secretek](https://docs.docker.com/engine/swarm/secrets/) · [SQLite UPSERT](https://www.sqlite.org/lang_upsert.html) · [SQLite WAL](https://www.sqlite.org/wal.html) · [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)
