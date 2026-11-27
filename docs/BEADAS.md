# Közzététel és beadás

A csomag tartalmazza a forrásokat és a Git-előzmény első commitját. A GitHub-tárolót a saját fiókodban tudod létrehozni. A telepítés egy saját Docker-gépet igényel. A példák Bash parancsok.

## 1. GitHub

A kicsomagolt `Torespont` mappában:

```bash
git status
gh auth login
gh repo create torespont-swarm-lab --public --source=. --remote=origin --push
gh repo view --json url --jq .url
```

Ha a név foglalt a fiókodban, adj másik nevet a létrehozáskor. Ha már be vagy jelentkezve, a bejelentkezési lépés kihagyható. Ha a választott kicsomagoló elhagyta a rejtett `.git` mappát, a repo létrehozása előtt futtasd: `git init -b main`, `git add .`, majd `git commit -m "Töréspont szavazólabor"`. A titok futásidőben keletkezik, nem része a tárolónak. [GitHub CLI](https://cli.github.com/manual/gh_repo_create)

Push után a repó Actions lapján a **Valódi Swarm-próba** workflow saját runneren építi a három image-et, telepíti a stacket, lefuttatja a hibakísérletet, majd próbálja a böngészős szavazást. Az eredmény a futás alatt a `swarm-meres` artifactban található, ha a mérésig eljutott. A CI-runnert a feladat végén megszüntetik. Az élő alkalmazás eközben a saját bemutatógépeden fut. [Workflow-artifactok](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts)

## 2. Indítás és nyilvános URL

1. Az első terminálban futtasd a `bash scripts/deploy.sh` parancsot. Nyisd meg a `http://localhost:8080` címet.
2. Telepítsd a gépedre a hivatalos `cloudflared` klienst. Második terminálban futtasd a `cloudflared tunnel --url http://127.0.0.1:8080` parancsot. [Letöltés](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/)
3. A kiírt teljes `https://…trycloudflare.com` címet nyisd meg telefonon mobilinternetről. Adj le egy szavazatot, majd olvasd vissza a nyugtát. Kivetítéshez opcionálisan használhatod a böngésződ QR-kódos megosztását.
4. Hagyd futni a tunnelt és az eredeti gépet. Új Quick Tunnel indításakor másik címet kapsz. Ha az oktató napokkal később is ellenőrzi, tartsd életben a hostot és a tunnelt, vagy saját domainen használj névvel ellátott, stabil tunnelt. A szolgáltatás célja mindkét esetben a helyi `http://127.0.0.1:8080`. [Quick Tunnel](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) · [Tartós beállítás](https://developers.cloudflare.com/tunnel/get-started/)

## 3. Valódi bizonyíték és beadási adatlap

A harmadik terminál szintén a projekt mappájában legyen. Futtasd:

```bash
python3 scripts/experiment.py --ask
```

A kérdésnél másold be a telefonod vagy a tanár böngészője által kapott **teljes nyugtaazonosítót**. Az eredmény az `evidence/swarm-…json` fájlba kerül. A `PASS` eredményhez az adatbázis-task cseréje után is a teljes eredeti nyugtának kell visszatérnie.

```bash
read -r -p "A kapott nyilvános HTTPS-cím: " PUBLIC_URL
python3 scripts/submission.py "$PUBLIC_URL"
```

A szkript a GitHubból kéri le a tároló URL-jét és láthatóságát, ellenőrzi a feltöltött alapértelmezett ág commitját, majd a nyilvános alkalmazásból visszaolvassa a helyi Swarm-mérés konkrét nyugtáját. A sikeres ellenőrzés után az `evidence/BEADAS.md` tartalmazza a működő címeket, a verziót és a mért adatokat. Ezt és a hivatkozott JSON-jegyzőkönyvet add be. A gépen telepített `gh` és hálózati kapcsolat szükséges.

A csomag melléklete a már elvégzett helyi folyamatpróba naplója. A saját Docker-futásod, a GitHub- és a tunnelcímed a fenti lépésekkel készül el.
