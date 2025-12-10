# 🤖 Bot Telegram CROUS - Surveillance de Logements Étudiants

[![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)](https://www.python.org/)
[![Telegram](https://img.shields.io/badge/Telegram-Bot-blue.svg)](https://core.telegram.org/bots)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

Un bot Telegram intelligent pour surveiller les disponibilités des logements CROUS en temps réel et notifier les utilisateurs.

## 📋 Fonctionnalités

### 🎯 Pour les utilisateurs
- **Inscription simple** : Nom + Ville de surveillance
- **Notifications personnalisées** : Alertes pour nouveaux logements
- **Deux modes** :
  - 🆓 **Gratuit** : 2 notifications/jour
  - 💎 **Premium** (5€/mois) : Notifications illimitées
- **Changement de ville** : À tout moment
- **Statut en temps réel** : Voir son activité

### ⚙️ Pour les administrateurs
- **Tableau de bord** : Statistiques détaillées
- **Gestion des compteurs** : Réinitialisation manuelle
- **Surveillance** : Logs et monitoring
- **Gestion des abonnements** : Activation/désactivation premium

### 🔧 Techniques
- **Scraping intelligent** : Vérification périodique du site CROUS
- **Base de données JSON** : Simple et efficace
- **Système de paiement** : Stripe & PayPal intégrés
- **Dockerisé** : Déploiement facile
- **API Telegram** : python-telegram-bot v20

## 🚀 Installation Rapide

### Prérequis
- Python 3.9+ ou Docker
- Compte Telegram avec @BotFather
- (Optionnel) Compte Stripe/PayPal pour paiements réels

### Méthode 1 : Avec Docker (Recommandé)

```bash
# 1. Cloner le projet
git clone https://github.com/tonusername/crous-telegram-bot.git
cd crous-telegram-bot

# 2. Configurer l'environnement
./deploy.sh setup

# 3. Démarrer le bot
./deploy.sh start





# 1. Cloner le projet
git clone https://github.com/tonusername/crous-telegram-bot.git
cd crous-telegram-bot

# 2. Installer les dépendances
pip install -r requirements.txt

# 3. Configurer les variables d'environnement
cp .env.example .env
# Éditer .env avec ton token Telegram

# 4. Lancer le bot
python main.py



# Obligatoire
TELEGRAM_BOT_TOKEN=ton_token_ici  # Obtenu via @BotFather

# Optionnel
ADMIN_IDS=[123456789,987654321]   # IDs admin Telegram
CHECK_INTERVAL=300                 # Secondes entre vérifications

# Paiements (optionnel)
STRIPE_SECRET_KEY=sk_test_...
STRIPE_PUBLIC_KEY=pk_test_...
PAYPAL_CLIENT_ID=...
PAYPAL_CLIENT_SECRET=...



