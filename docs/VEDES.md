# Töréspont a katedrán

## Nyolcperces bemutató

Készíts elő két ablakot egymás mellett. Az egyikben az alkalmazás publikus címe, a másikban a projekt mappájában nyitott terminál legyen. Már az óra előtt építsd meg az image-eket. A védéshez használható egyoldalas parancslap a [nyomtatható jegyzetben](Vedesi_lap.pdf) található.

| Idő | Mit mutass? | Mit mondhatsz? |
|---|---|---|
| 0:00–0:50 | Nyilvános URL. Kérd meg az oktatót, hogy szavazzon. A te böngésződben is legyen egy friss nyugta. | „Ön választja ki a bizonyítékot. Ezt a nyugtát melyik folyamat állította ki? Mi történik vele, ha épp azt a folyamatot állítom le?” |
| 0:50–1:50 | `docker stack services torespont`, majd a README ábrája. | „A frontend egy virtuális címre küld. Három API tud válaszolni. Az eredeti író azonosítója a szavazattal együtt kerül a tartós adatbázisba.” |
| 1:50–2:40 | Nyugtaazonosító, „Elmentette” mező, majd „Nyugta visszaolvasása”. | „A nyugta írója része a mentett rekordnak. A mostani olvasó a jelen kérést kiszolgáló példány. Már a leállítás előtt is eltérhetnek.” |
| 2:40–4:15 | Futtasd a `python3 scripts/experiment.py --ask` parancsot. Illeszd be a teljes, friss UUID-t. Mutasd a terminált. | „Előbb öt példányt kérek. Mind az ötnek válaszolnia kell a webes útvonalon. A program ezután kikeresi a nyugtát ténylegesen elmentő konténert, és leállítja.” |
| 4:15–5:15 | `docker service ps --no-trunc torespont_api`, a JSON `replacement` mezője, majd a nyugta visszaolvasása. | „Ugyanaz a slot, új taskazonosító. A rendszer most másik folyamatból is pontosan visszaadja az eredeti írót, időt és választ.” |
| 5:15–6:20 | A JSON-ból `replacement_running_s`, `replacement_observed_http_s`, `api_failure_window`. | „Ennyi idő után látta futni a megfigyelő az új taskot, ennyi után jött meg tőle az első HTTP-válasz. A köztes ablakban ennyi teljes nyugtaolvasás sikerült az összes próbából.” Olvasd fel a **saját** számaidat. |
| 6:20–7:15 | `db_tasks` és a teljes `receipt_before`, `receipt_after` a jegyzőkönyvben. | „Az adatbázis folyamata is új. A névvel ellátott helyi kötet ugyanaz, ezért minden mezőt karakterpontosan visszakaptunk.” |
| 7:15–8:00 | Vissza a közönség eredményéhez. Az oktató nyissa meg a saját nyugtáját. | „Melyik hibát vizsgáltuk? Egy alkalmazáspéldány elvesztését és az adattároló folyamat cseréjét. A gép és a lemez elvesztése új kísérletet és más adatvédelmet igényelne.” |

Az automatizált próba a környezettől függően hamarabb is befejeződhet. A lépések és az azonosítók visszakereshetők a jegyzőkönyvből. Az adatbázis cseréje alatt előfordulhat átmeneti olvasási hiba. Ilyenkor mutasd meg az állapotot, majd olvasd vissza ismét ugyanazt a nyugtát.

## Várható védési kérdések

**1. Mi indította el a cserepéldányt?** A manager a szolgáltatás kívánt replikaszámát egyezteti a taskok tényleges állapotával. A mérőprogram a hiba kiváltásához a konténert állítja le. A csere API indítására nem ad parancsot. A feladat előélete és a szkript forrása együtt ellenőrizhető.

**2. Miért lehet ugyanaz a sorszám a régi és az új folyamatnál?** A slot a replikált szolgáltatás egyik logikai helye. A cseretask új, teljes azonosítót kap. A felület az olvashatóság kedvéért rövidít, a JSON-ban a teljes ID szerepel.

**3. Miért nem kell az API-knak egymás memóriáját szinkronizálniuk?** A szavazat és a deduplikációs kulcs ugyanabban az adatbázisban van. Az API tranzakció után válaszol. Ha a commit után elveszik a válasz, az újraküldés ugyanazt a tárolt eredményt kapja.

**4. Ez pontosan egyszeri üzenetkézbesítés?** A hálózat több példányban is továbbíthatja a műveletet. Az adatbázis **egy kulcshoz egy tartós hatást** enged. Új kulccsal új szavazat hozható létre. Azonos kulccsal más választ küldve a kliens 409-et kap.

**5. Miért SQLite, és miért csak egy adatbázis?** Egy kis tantermi munkaterheléshez elegendő a tranzakciós írás és a gyors helyi olvasás. Egy folyamat birtokolja a fájlt és a kötetet. A megoldás az API skálázását izolálja. Ha az írási kapacitás vagy a géphibatűrés lenne a cél, külön replikált adatbázis-architektúrát és annak konzisztenciáját is mérni kellene.

**6. Miért nyit a proxy új kapcsolatot?** A Swarm virtuális címe kapcsolatonként irányít a backendhez. A tartósan újrahasznált upstream kapcsolat több HTTP-kérést is ugyanazon az API-n tarthat. A demó friss TCP-kapcsolatokkal teszi könnyebben megfigyelhetővé a replikákat. Ez többletköltség, a kapott válaszidők ehhez a konfigurációhoz tartoznak.

**7. Miért kettő az overlay?** A web eléri az API-t a `front` hálózaton. Az API külön `data` hálózaton éri el az adatbázist. Egyedül a web publikál portot. Az adathálózat forgalmát a tagság korlátozza. A belső HTTP-kapcsolat külön TLS-t ebben a változatban nem használ.

**8. Mit jelent, ha nulla hibát mértél?** A kliens által az adott időablakban mintavételezett összes nyugtaolvasás sikerült. Lassú vagy két minta közé eső hibát ez nem zár ki. Mondd mellé az ablakot és a mintaszámot. Hosszabb vizsgálathoz sok ismétlés, eltérő terhelés és több kliens kellene.

**9. Miért nem nő feltétlenül az áteresztőképesség háromról öt API-ra váltva?** Ez a próba a dolgozó példányok számát és a kiszolgálhatóságot bizonyítja. Az adatbázis az írásokat sorosítja, és minden szolgáltatás ugyanazt a gépet használja. Áteresztőképességhez külön, szabályozott terheléses teszt és több adattárolási profil szükséges.

**10. Mi történik, ha maga a gép vagy a lemez elvész?** Az egycsomópontos Swarm leáll, az önhelyreállítás nem véd a teljes host kiesésétől. Több csomóponton is elérhető image-ek, megfelelő manager-kvórum, replikált vagy visszaállítható adattárolás, valamint visszaállítási próbák kellenének a bővített hibamodellhez.

## Ha elfogy az idő vagy megszakad az internet

Három percben elegendő egy szavazat, az író leállítása és ugyanazon nyugta visszaolvasása. A helyi `localhost:8080` címen a Swarm-kísérlet internetkimaradás esetén is fut az előre megépített image-ekkel. Ha a publikus címen indítottad a szavazatot, a helyi felületen a böngésző másik webhelytárolót használ. A teljes UUID-val a terminálból ugyanazt a rekordot eléred:

```bash
read -r -p "Nyugta azonosítója: " NYUGTA
curl -fsS "http://127.0.0.1:8080/api/receipts/$NYUGTA" | python3 -m json.tool
```

Korábbi Swarm-jegyzőkönyvet visszajátszva nevezd meg a futásának idejét. A mellékelt helyi folyamatpróba az alkalmazás működését igazolja. A Dockeres ütemezés bizonyítéka a tényleges Swarm-jegyzőkönyv.
