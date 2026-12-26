# Bibliothèque de secours de Lhavy.com

[Consulter les textes en lecture seule](https://f1asmr-v6.github.io/lhavy-secours/)

Cette copie permet de lire les articles et les pages publics lorsque le site principal est indisponible. Ajoute le lien à tes favoris pour pouvoir le retrouver pendant une panne.

Le sommaire indique la date de la copie. Les textes et la feuille de style sont hébergés ensemble. Les liens marqués ↗ et les documents PDF restent sur leurs sites d’origine. Les illustrations indisponibles pendant la préparation peuvent être absentes.

## Mettre la copie à jour

Depuis GitHub, ouvrir **Actions** puis **Publier la bibliothèque de secours**. Utiliser **Run workflow** sur la branche `main` lorsque le site principal est accessible. Une modification du générateur, de la feuille de style ou du workflow sur cette branche lance aussi une nouvelle publication. Aucune synchronisation périodique n’est programmée.

Le programme lit les contenus publiés par l’API publique de WordPress. Il écarte les contenus protégés par mot de passe, reconstruit les liens internes et vérifie les fichiers avant publication. Les formulaires, les commentaires et les comptes utilisateurs ne sont pas repris. Une copie déjà déployée reste consultable en cas d’échec de la construction suivante.

Cette version est un instantané. Une modification ou un retrait sur le site d’origine nécessite de republier la copie. Elle ne permet pas de restaurer une installation WordPress.
