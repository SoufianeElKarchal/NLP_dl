# Relier Spring Boot au modèle de résumé

Le backend de Soufiane envoie le texte arabe à FastAPI par HTTP. FastAPI prépare les trois entrées et génère le résumé avec le checkpoint sélectionné. Le client Spring reçoit une chaîne JSON en UTF-8.

## Démarrage sur le PC du modèle

Depuis la racine du projet, sous PowerShell, utiliser le Python du venv existant.

```powershell
cd model/ProductionLab
..\..\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Avec le venv activé, la commande équivalente est `python -m uvicorn api:app --host 127.0.0.1 --port 8000`. Si le port est occupé, choisir par exemple `--port 8001` puis reporter ce port dans l’URL Spring et dans Swagger.

Au démarrage, FastAPI charge les embeddings et le vocabulaire de `model/mockups` ainsi que `model/results_junior/<exécution>/best_model.pt`. Le nom d’exécution vient de `model/results_junior/current_run.txt`. Pour un autre corpus, définir `SUMMARY_DATA_DIR` et éventuellement `SUMMARY_CHECKPOINT` avec des chemins absolus avant de lancer le serveur. Redémarrer le processus après remplacement des ressources.

## Routes

| Méthode et chemin | Requête | Réponse |
|---|---|---|
| `GET /health` | Aucune | `files` détaille les trois fichiers, `files_ready` leur présence, `model_loaded` le chargement et `error` le diagnostic |
| `POST /summarize` | Objet avec `text` uniquement | Objet avec `summary` |
| `POST /preprocess` | Même requête | `text_tokens`, `keyword_tokens` et `named_entities` pour le débogage |

Envoyer `Content-Type: application/json`. Exemple de requête issue du premier document de test synthétique.

```json
{"text":"وزعت جمعية التضامن في مكناس مساعدات غذائية على أسر محتاجة."}
```

Prédiction du checkpoint livré pour ce texte.

```json
{"summary":"وزعت جمعية التضامن مساعدات غذائية في مكناس"}
```

Le statut 200 de `/health` indique que le serveur répond. Vérifier aussi `model_loaded` avant la démonstration. Un appel invalide renvoie 422, notamment pour un texte absent, blanc, sans mot, de plus de 50 000 caractères ou pour un champ supplémentaire. Une ressource manquante, un checkpoint incompatible ou une préparation indisponible au chargement donnent 503 sur les routes POST. Le champ JSON `detail` explique l’erreur.

Dans [Swagger local](http://127.0.0.1:8000/docs), exécuter `GET /health`, puis ouvrir `POST /summarize`, choisir **Try it out**, coller le JSON et cliquer sur **Execute**.

## Appel depuis Spring Boot

Exemple avec `RestClient` (Spring Framework 6.1 ou ultérieur) et les convertisseurs JSON du starter Web. Dans `application.properties`, définir `summary.base-url=http://127.0.0.1:8000`. Le service peut ensuite être injecté dans le contrôleur du backend. [Documentation Spring](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class ArabicSummaryClient {
    private final RestClient client;

    public ArabicSummaryClient(@Value("${summary.base-url}") String url) {
        this.client = RestClient.builder().baseUrl(url).build();
    }

    public record Request(String text) {}
    public record Response(String summary) {}

    public String summarize(String text) {
        Response response = client.post()
                .uri("/summarize")
                .contentType(MediaType.APPLICATION_JSON)
                .body(new Request(text))
                .retrieve()
                .body(Response.class);
        return response.summary();
    }
}
```

## Deux ordinateurs sur le réseau local

Sur le PC du modèle, relever l’IPv4 privée de l’adaptateur Wi-Fi ou Ethernet avec `ipconfig`. Si elle est par exemple `192.168.1.20`, lancer depuis `ProductionLab` la commande suivante.

```powershell
..\..\.venv\Scripts\python.exe -m uvicorn api:app --host 192.168.1.20 --port 8000
```

Depuis le PC de Soufiane, ouvrir `http://192.168.1.20:8000/health` et configurer `summary.base-url=http://192.168.1.20:8000`. Les deux PC doivent être sur le même réseau privé. Si le pare-feu bloque la connexion, autoriser le port TCP choisi sur le profil privé pour l’IP du PC de Soufiane. Conserver le routeur sans redirection de port Internet.
