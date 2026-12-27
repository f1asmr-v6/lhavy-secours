# Bibliothèque de secours de Lhavy.com

[Consulter la bibliothèque](https://f1asmr-v6.github.io/lhavy-secours/) · [Ouvrir les PDF](https://f1asmr-v6.github.io/lhavy-secours/pdf.html)

Cette copie permet de lire les articles, les pages et les PDF publics lorsque le site principal est indisponible. Ajoute le lien à tes favoris pour pouvoir le retrouver pendant une panne.

Le sommaire indique la date de la copie. GitHub Pages héberge les textes, la feuille de style et les PDF de Lhavy. Le menu PDF regroupe les ouvrages par page d’origine et indique leur taille. Les liens externes marqués ↗, y compris les PDF d’autres sites, dépendent de leurs hébergeurs. Les illustrations indisponibles pendant la préparation peuvent être absentes.

## Mettre la copie à jour

GitHub Actions synchronise automatiquement les articles, les pages et les PDF publics **tous les jours à 4 h 37, heure de Paris**, été comme hiver. GitHub peut lancer la tâche avec un peu de retard.

Pour actualiser la copie entre deux passages, ouvrir [Publier la bibliothèque de secours](https://github.com/f1asmr-v6/lhavy-secours/actions/workflows/publier.yml) et choisir **Run workflow** sur la branche `main`. Les modifications du générateur, de la feuille de style ou du workflow sur cette branche déclenchent également une publication.

Le programme lit les contenus publiés par l’API publique de WordPress. Il écarte les contenus protégés par mot de passe, reconstruit les liens internes et vérifie les fichiers avant publication. Les formulaires, les commentaires et les comptes utilisateurs ne sont pas repris. Une copie déjà déployée reste consultable en cas d’échec de la construction suivante.

Cette version est un instantané. Une modification ou un retrait sur le site d’origine apparaît lors de la prochaine publication réussie. Elle ne permet pas de restaurer une installation WordPress.

## Comment les PDF sont conservés

À chaque exécution, le programme recense les PDF publics de la médiathèque WordPress et les liens PDF des pages et des articles publiés. Il inclut les documents publics sans page parente. Les documents privés ou protégés, les fichiers hors médiathèque sans référence publique et les sites tiers restent hors du périmètre.

Les lecteurs ouvrent directement la copie GitHub depuis la page de l’auteur ou depuis le catalogue. Le programme conserve les fichiers à l’identique. Un cache de construction accélère les téléchargements suivants. Les réponses HTTP conditionnelles ne sont utilisées qu’après vérification de la copie en cache. Si GitHub purge le cache, la publication en ligne reste indépendante et la prochaine construction téléchargera les PDF à nouveau.

La construction vérifie les tailles, la structure du PDF, les empreintes SHA-256 et les liens locaux. Si une source échoue, si un fichier est tronqué ou si la capacité de [GitHub Pages](https://docs.github.com/fr/pages/getting-started-with-github-pages/github-pages-limits) est dépassée, la publication s’arrête avant le déploiement. La dernière version déployée reste disponible. Au-delà de 900 Mo, un avertissement apparaît dans GitHub Actions.

Après le déploiement, GitHub Actions compare le catalogue publié avec [l’inventaire](https://f1asmr-v6.github.io/lhavy-secours/pdf-inventaire.json). Il relit tous les PDF publiés lorsque le cache évolue, après une modification du code ou sur demande manuelle. Sinon il contrôle un PDF en plus du catalogue. Un échec de ce contrôle après publication est signalé dans Actions.

## Suivi des publications

Le [bilan de publication](SUIVI.md) présente la dernière mise en ligne réussie et les résultats des 30 dernières exécutions terminées. GitHub Actions le recalcule le **1er et le 15 de chaque mois à 6 h 17, heure de Paris**. Une actualisation manuelle est également possible depuis [Vérifier les publications de la bibliothèque](https://github.com/f1asmr-v6/lhavy-secours/actions/workflows/suivi.yml).

Quand les résultats changent, la tâche enregistre une nouvelle version de `SUIVI.md` sur `main`. Elle ne relance pas la publication du site et utilise le jeton temporaire intégré à GitHub Actions. Elle reste indépendante du serveur WordPress et rend aussi visibles les échecs de synchronisation.

Ces mises à jour régulières maintiennent une activité dans le dépôt. [GitHub désactive les exécutions planifiées](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) après 60 jours sans activité dans un dépôt public. Si les deux tâches sont interrompues pendant une longue période, vérifier leur état dans **Actions** et utiliser **Enable workflow** pour chacune des tâches désactivées.
