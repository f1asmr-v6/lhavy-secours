# Bibliothèque de secours de Lhavy.com

[Consulter les textes en lecture seule](https://f1asmr-v6.github.io/lhavy-secours/)

Cette copie permet de lire les articles et les pages publics lorsque le site principal est indisponible. Ajoute le lien à tes favoris pour pouvoir le retrouver pendant une panne.

Le sommaire indique la date de la copie. Les textes et la feuille de style sont hébergés ensemble. Les liens marqués ↗ et les documents PDF restent sur leurs sites d’origine. Les illustrations indisponibles pendant la préparation peuvent être absentes.

## Mettre la copie à jour

GitHub Actions synchronise automatiquement les articles et les pages publics **tous les jours à 4 h 37, heure de Paris**, été comme hiver. GitHub peut lancer la tâche avec un peu de retard.

Pour actualiser la copie entre deux passages, ouvrir [Publier la bibliothèque de secours](https://github.com/f1asmr-v6/lhavy-secours/actions/workflows/publier.yml) et choisir **Run workflow** sur la branche `main`. Les modifications du générateur, de la feuille de style ou du workflow sur cette branche déclenchent également une publication.

Le programme lit les contenus publiés par l’API publique de WordPress. Il écarte les contenus protégés par mot de passe, reconstruit les liens internes et vérifie les fichiers avant publication. Les formulaires, les commentaires et les comptes utilisateurs ne sont pas repris. Une copie déjà déployée reste consultable en cas d’échec de la construction suivante.

Cette version est un instantané. Une modification ou un retrait sur le site d’origine apparaît lors de la prochaine publication réussie. Elle ne permet pas de restaurer une installation WordPress.

## Suivi des publications

Le [bilan de publication](SUIVI.md) présente la dernière mise en ligne réussie et les résultats des 30 dernières exécutions terminées. GitHub Actions le recalcule le **1er et le 15 de chaque mois à 6 h 17, heure de Paris**. Une actualisation manuelle est également possible depuis [Vérifier les publications de la bibliothèque](https://github.com/f1asmr-v6/lhavy-secours/actions/workflows/suivi.yml).

Quand les résultats changent, la tâche enregistre une nouvelle version de `SUIVI.md` sur `main`. Elle ne relance pas la publication du site et utilise le jeton temporaire intégré à GitHub Actions. Elle reste indépendante du serveur WordPress et rend aussi visibles les échecs de synchronisation.

Ces mises à jour régulières maintiennent une activité dans le dépôt. [GitHub désactive les exécutions planifiées](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) après 60 jours sans activité dans un dépôt public. Si les deux tâches sont interrompues pendant une longue période, vérifier leur état dans **Actions** et utiliser **Enable workflow** pour chacune des tâches désactivées.
