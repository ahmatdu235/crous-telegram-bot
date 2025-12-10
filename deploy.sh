#!/bin/bash

# Script de déploiement pour le bot Telegram CROUS
# Version: 1.0.0
# Auteur: [Ton Nom]

set -e  # Arrêter en cas d'erreur

# Couleurs pour les messages
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
PROJECT_NAME="telegram-crous-bot"
PROJECT_DIR=$(pwd)
BACKUP_DIR="${PROJECT_DIR}/backups"
LOG_DIR="${PROJECT_DIR}/logs"
DATA_DIR="${PROJECT_DIR}/data"
ENV_FILE="${PROJECT_DIR}/.env"
DOCKER_COMPOSE_FILE="${PROJECT_DIR}/docker-compose.yml"

# Fonctions d'affichage
print_header() {
    echo -e "\n${BLUE}========================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}========================================${NC}\n"
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_info() {
    echo -e "${BLUE}ℹ $1${NC}"
}

# Vérifier les prérequis
check_requirements() {
    print_header "Vérification des prérequis"
    
    # Vérifier Docker
    if command -v docker &> /dev/null; then
        print_success "Docker est installé"
        docker_version=$(docker --version | cut -d' ' -f3 | sed 's/,//')
        print_info "Version: $docker_version"
    else
        print_error "Docker n'est pas installé"
        print_info "Installez Docker: https://docs.docker.com/get-docker/"
        exit 1
    fi
    
    # Vérifier Docker Compose
    if command -v docker-compose &> /dev/null; then
        print_success "Docker Compose est installé"
        compose_version=$(docker-compose --version | cut -d' ' -f3 | sed 's/,//')
        print_info "Version: $compose_version"
    else
        # Vérifier Docker Compose V2
        if docker compose version &> /dev/null; then
            print_success "Docker Compose V2 est installé"
        else
            print_error "Docker Compose n'est pas installé"
            print_info "Installez Docker Compose: https://docs.docker.com/compose/install/"
            exit 1
        fi
    fi
    
    # Vérifier les permissions
    if [ ! -w "${PROJECT_DIR}" ]; then
        print_error "Permissions d'écriture manquantes sur le répertoire du projet"
        exit 1
    fi
    
    print_success "Tous les prérequis sont satisfaits"
}

# Initialiser l'environnement
setup_environment() {
    print_header "Configuration de l'environnement"
    
    # Créer les répertoires nécessaires
    for dir in "${BACKUP_DIR}" "${LOG_DIR}" "${DATA_DIR}"; do
        if [ ! -d "${dir}" ]; then
            mkdir -p "${dir}"
            print_success "Répertoire créé: ${dir}"
        else
            print_info "Répertoire existe déjà: ${dir}"
        fi
    done
    
    # Vérifier le fichier .env
    if [ ! -f "${ENV_FILE}" ]; then
        print_warning "Fichier .env non trouvé"
        
        # Copier le template .env.example
        if [ -f "${PROJECT_DIR}/.env.example" ]; then
            cp "${PROJECT_DIR}/.env.example" "${ENV_FILE}"
            print_success "Fichier .env créé à partir du template"
            print_info "Éditez le fichier .env pour configurer votre bot"
        else
            print_error "Template .env.example non trouvé"
            exit 1
        fi
    else
        print_success "Fichier .env trouvé"
    fi
    
    # Demander le token Telegram si manquant
    if grep -q "TON_TOKEN_ICI" "${ENV_FILE}"; then
        print_warning "Token Telegram non configuré"
        read -p "Entrez votre token Telegram Bot: " telegram_token
        
        if [ -n "${telegram_token}" ]; then
            sed -i "s/TON_TOKEN_ICI/${telegram_token}/g" "${ENV_FILE}"
            print_success "Token Telegram mis à jour"
        else
            print_error "Token Telegram requis"
            exit 1
        fi
    fi
    
    # Vérifier les permissions des fichiers
    chmod 600 "${ENV_FILE}" 2>/dev/null || true
    chmod +x "${PROJECT_DIR}/main.py" 2>/dev/null || true
    
    print_success "Environnement configuré avec succès"
}

# Construire les images Docker
build_docker() {
    print_header "Construction des images Docker"
    
    if [ -f "${DOCKER_COMPOSE_FILE}" ]; then
        print_info "Construction avec Docker Compose..."
        docker-compose build --no-cache
        
        if [ $? -eq 0 ]; then
            print_success "Images construites avec succès"
        else
            print_error "Échec de la construction des images"
            exit 1
        fi
    else
        print_error "Fichier docker-compose.yml non trouvé"
        exit 1
    fi
}

# Démarrer le bot
start_bot() {
    print_header "Démarrage du bot"
    
    if [ -f "${DOCKER_COMPOSE_FILE}" ]; then
        print_info "Démarrage avec Docker Compose..."
        docker-compose up -d
        
        if [ $? -eq 0 ]; then
            print_success "Bot démarré avec succès"
            
            # Afficher les logs
            echo -e "\n${YELLOW}Affichage des logs (Ctrl+C pour quitter):${NC}"
            docker-compose logs -f
        else
            print_error "Échec du démarrage du bot"
            exit 1
        fi
    else
        print_error "Fichier docker-compose.yml non trouvé"
        exit 1
    fi
}

# Arrêter le bot
stop_bot() {
    print_header "Arrêt du bot"
    
    if [ -f "${DOCKER_COMPOSE_FILE}" ]; then
        docker-compose down
        print_success "Bot arrêté"
    else
        print_error "Fichier docker-compose.yml non trouvé"
        exit 1
    fi
}

# Redémarrer le bot
restart_bot() {
    print_header "Redémarrage du bot"
    
    if [ -f "${DOCKER_COMPOSE_FILE}" ]; then
        docker-compose restart
        print_success "Bot redémarré"
    else
        print_error "Fichier docker-compose.yml non trouvé"
        exit 1
    fi
}

# Mettre à jour le bot
update_bot() {
    print_header "Mise à jour du bot"
    
    # Sauvegarder les données
    backup_data
    
    # Arrêter le bot
    stop_bot
    
    # Récupérer les dernières modifications
    print_info "Récupération des dernières modifications..."
    if [ -d ".git" ]; then
        git pull origin main
        print_success "Code mis à jour depuis Git"
    else
        print_warning "Répertoire Git non trouvé - mise à jour manuelle nécessaire"
    fi
    
    # Reconstruire les images
    build_docker
    
    # Redémarrer le bot
    start_bot
}

# Sauvegarder les données
backup_data() {
    print_header "Sauvegarde des données"
    
    TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
    BACKUP_FILE="${BACKUP_DIR}/backup_${TIMESTAMP}.tar.gz"
    
    # Sauvegarder les fichiers importants
    tar -czf "${BACKUP_FILE}" \
        "${DATA_DIR}" \
        "${ENV_FILE}" \
        "${PROJECT_DIR}"/*.json \
        "${PROJECT_DIR}"/*.py \
        --exclude="__pycache__" \
        --exclude="*.pyc"
    
    if [ $? -eq 0 ]; then
        BACKUP_SIZE=$(du -h "${BACKUP_FILE}" | cut -f1)
        print_success "Sauvegarde créée: ${BACKUP_FILE} (${BACKUP_SIZE})"
        
        # Garder seulement les 5 dernières sauvegardes
        ls -t "${BACKUP_DIR}"/backup_*.tar.gz 2>/dev/null | tail -n +6 | xargs -r rm
    else
        print_error "Échec de la sauvegarde"
    fi
}

# Restaurer les données
restore_backup() {
    print_header "Restauration des données"
    
    # Lister les sauvegardes disponibles
    BACKUPS=("${BACKUP_DIR}"/backup_*.tar.gz)
    
    if [ ${#BACKUPS[@]} -eq 0 ] || [ ! -f "${BACKUPS[0]}" ]; then
        print_error "Aucune sauvegarde disponible"
        return 1
    fi
    
    echo -e "${YELLOW}Sauvegardes disponibles:${NC}"
    select BACKUP_FILE in "${BACKUPS[@]}"; do
        if [ -n "${BACKUP_FILE}" ]; then
            break
        fi
    done
    
    print_warning "Cette opération écrasera les données actuelles !"
    read -p "Confirmez la restauration (oui/non): " confirmation
    
    if [ "${confirmation}" != "oui" ]; then
        print_info "Restauration annulée"
        return 0
    fi
    
    # Arrêter le bot
    stop_bot
    
    # Restaurer les fichiers
    print_info "Restauration en cours..."
    tar -xzf "${BACKUP_FILE}" -C /
    
    if [ $? -eq 0 ]; then
        print_success "Données restaurées depuis: ${BACKUP_FILE}"
        
        # Redémarrer le bot
        start_bot
    else
        print_error "Échec de la restauration"
    fi
}

# Vérifier l'état du bot
check_status() {
    print_header "État du bot"
    
    if [ -f "${DOCKER_COMPOSE_FILE}" ]; then
        docker-compose ps
        
        # Afficher les logs récents
        echo -e "\n${YELLOW}Logs récents:${NC}"
        docker-compose logs --tail=20
    else
        print_error "Fichier docker-compose.yml non trouvé"
    fi
}

# Nettoyer le système
clean_system() {
    print_header "Nettoyage du système"
    
    print_warning "Cette opération supprimera les conteneurs, images et volumes non utilisés"
    read -p "Confirmez le nettoyage (oui/non): " confirmation
    
    if [ "${confirmation}" != "oui" ]; then
        print_info "Nettoyage annulé"
        return 0
    fi
    
    # Arrêter et supprimer les conteneurs
    docker-compose down -v
    
    # Nettoyer les ressources Docker
    docker system prune -af
    docker volume prune -f
    
    print_success "Système nettoyé"
}

# Afficher l'aide
show_help() {
    print_header "Aide - Script de déploiement"
    
    echo -e "${GREEN}Usage:${NC} ./deploy.sh [COMMANDE]"
    echo -e ""
    echo -e "${GREEN}Commandes disponibles:${NC}"
    echo -e "  ${BLUE}setup${NC}      - Configurer l'environnement"
    echo -e "  ${BLUE}start${NC}      - Démarrer le bot"
    echo -e "  ${BLUE}stop${NC}       - Arrêter le bot"
    echo -e "  ${BLUE}restart${NC}    - Redémarrer le bot"
    echo -e "  ${BLUE}update${NC}     - Mettre à jour le bot"
    echo -e "  ${BLUE}backup${NC}     - Sauvegarder les données"
    echo -e "  ${BLUE}restore${NC}    - Restaurer une sauvegarde"
    echo -e "  ${BLUE}status${NC}     - Vérifier l'état du bot"
    echo -e "  ${BLUE}clean${NC}      - Nettoyer le système"
    echo -e "  ${BLUE}help${NC}       - Afficher cette aide"
    echo -e ""
    echo -e "${GREEN}Exemples:${NC}"
    echo -e "  ./deploy.sh setup"
    echo -e "  ./deploy.sh start"
    echo -e "  ./deploy.sh update"
    echo -e ""
}

# Menu principal
main() {
    case "$1" in
        "setup")
            check_requirements
            setup_environment
            build_docker
            ;;
        "start")
            check_requirements
            start_bot
            ;;
        "stop")
            stop_bot
            ;;
        "restart")
            restart_bot
            ;;
        "update")
            check_requirements
            update_bot
            ;;
        "backup")
            backup_data
            ;;
        "restore")
            restore_backup
            ;;
        "status")
            check_status
            ;;
        "clean")
            clean_system
            ;;
        "help"|"")
            show_help
            ;;
        *)
            print_error "Commande inconnue: $1"
            show_help
            exit 1
            ;;
    esac
}

# Vérifier si le script est exécuté directement
if [ "$0" = "${BASH_SOURCE[0]}" ]; then
    # Rendre le script exécutable
    chmod +x "$0"
    
    # Exécuter la commande
    main "$1"
fi