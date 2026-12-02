# Bot Telegram TikTok (Render)

Bot Telegram en Python : l'utilisateur envoie un lien TikTok public, puis choisit Normal (jusqu'à 720p si proposé) ou HD (meilleure qualité proposée). Le bot renvoie la vidéo dans Telegram.

## Limites importantes

- Utilise uniquement des vidéos publiques que tu as le droit de télécharger.
- Le bot ne contourne pas les comptes privés, les restrictions d'accès, les protections ou les limitations de TikTok.
- La disponibilité d'une version sans filigrane dépend des fichiers/flux réellement fournis par TikTok et par yt-dlp : elle n'est pas garantie.
- Le bot est limité à 45 Mo par défaut, car l'API Bot Telegram hébergée par Telegram impose une limite de taille aux envois.
- TikTok peut modifier son site ; mets `yt-dlp` à jour si les téléchargements cessent de fonctionner.
- Pour une utilisation régulière, surveille les coûts Render et les quotas Telegram.

## 1. Créer le bot Telegram

1. Ouvre Telegram et cherche **@BotFather**.
2. Envoie `/newbot`, choisis un nom et un identifiant.
3. Copie le token fourni. Ne le partage jamais et ne le publie pas sur GitHub.

## 2. Mettre le projet sur GitHub

1. Décompresse `tiktok_telegram_bot.zip`.
2. Crée un dépôt GitHub privé.
3. Ajoute les fichiers du projet (`main.py`, `requirements.txt`, `render.yaml`, etc.).
4. Fais un commit.

## 3. Déployer sur Render

1. Connecte-toi à https://render.com et relie ton compte GitHub.
2. Dans Render, choisis **New + → Blueprint** puis sélectionne le dépôt.
3. Render détecte `render.yaml`. Lance le déploiement.
4. Dans les variables d'environnement du service, renseigne :
   - `BOT_TOKEN` : le token de BotFather.
   - `WEBHOOK_URL` : l'URL HTTPS du service Render, par exemple `https://tiktok-telegram-bot.onrender.com` (sans `/` final).
   - `WEBHOOK_SECRET` : Render peut générer cette valeur via le Blueprint ; sinon utilise une chaîne aléatoire longue (lettres et chiffres).
5. Attends que le service soit déployé. Ouvre `https://TON-SERVICE.onrender.com/` : tu dois voir `{"status":"ok","service":"tiktok-telegram-bot"}`.
6. Ouvre ton bot Telegram, appuie sur **Start** et envoie un lien TikTok public.

## 4. Tester

- Envoie `/start`.
- Envoie un lien TikTok public.
- Choisis Normal ou HD.
- Le bot répond avec la vidéo si elle est accessible et si le fichier respecte la limite.

## 5. Déploiement manuel (si tu ne veux pas utiliser Blueprint)

Créer un **Web Service** sur Render :
- Runtime : Python
- Build command : `pip install -r requirements.txt`
- Start command : `uvicorn main:api --host 0.0.0.0 --port $PORT`
- Health check path : `/`

Ajouter les variables `BOT_TOKEN`, `WEBHOOK_SECRET`, `WEBHOOK_URL`, `MAX_FILE_MB=45`.

## Dépannage

- **Bot muet** : vérifie les logs Render et que `WEBHOOK_URL` correspond exactement à l'URL HTTPS publique du service.
- **Erreur de token** : regénère le token avec BotFather et remplace `BOT_TOKEN`.
- **Téléchargement impossible** : vérifie que la vidéo est publique ; mets à jour `yt-dlp` et redéploie.
- **Vidéo trop lourde** : baisse `MAX_FILE_MB` ou choisis une vidéo plus courte. Ne relève pas la limite sans vérifier les limites Telegram.
- **Service en veille** : selon le plan Render, un service peut s'endormir ou nécessiter un plan payant pour rester disponible. Le bot répondra lorsque le service sera réveillé.

## Sécurité

Ne mets jamais le token dans le code ou dans le dépôt. Utilise uniquement les variables d'environnement Render. Si le token a été exposé, révoque-le via BotFather.


## Accès privé
La variable `ALLOWED_USER_IDS` est obligatoire. Mets-y ton identifiant Telegram numérique (`8838728587`). Pour autoriser plusieurs personnes, sépare les identifiants par des virgules. Les autres utilisateurs sont ignorés.

## Dépannage du token
Si les logs affichent `404 Not Found` sur `getMe`, vérifie que `BOT_TOKEN` contient le vrai token fourni par @BotFather, et non le texte d'exemple. Ne partage jamais ce token.
