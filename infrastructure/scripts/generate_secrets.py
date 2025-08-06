#!/usr/bin/env python3
"""
Generate secure secrets for the Multi-Tenant SaaS Platform.

This script helps generate secure passwords, secret keys, and password hashes
for use in the .env configuration file.
"""

import secrets
import string
import bcrypt
import argparse
import sys
from typing import Optional


def generate_secret_key(length: int = 32) -> str:
    """Generate a secure secret key."""
    return secrets.token_urlsafe(length)


def generate_password(length: int = 24, 
                     include_uppercase: bool = True,
                     include_lowercase: bool = True,
                     include_numbers: bool = True,
                     include_special: bool = True) -> str:
    """Generate a secure password with specified requirements."""
    # Build character set
    characters = ""
    required_chars = []
    
    if include_lowercase:
        characters += string.ascii_lowercase
        required_chars.append(secrets.choice(string.ascii_lowercase))
    
    if include_uppercase:
        characters += string.ascii_uppercase
        required_chars.append(secrets.choice(string.ascii_uppercase))
    
    if include_numbers:
        characters += string.digits
        required_chars.append(secrets.choice(string.digits))
    
    if include_special:
        special_chars = "!@#$%^&*()_+-=[]{}|;:,.<>?"
        characters += special_chars
        required_chars.append(secrets.choice(special_chars))
    
    if not characters:
        raise ValueError("At least one character type must be included")
    
    # Generate remaining characters
    remaining_length = max(length - len(required_chars), 0)
    password_chars = required_chars + [secrets.choice(characters) for _ in range(remaining_length)]
    
    # Shuffle to avoid predictable patterns
    secrets.SystemRandom().shuffle(password_chars)
    
    return ''.join(password_chars)


def hash_password(password: str) -> str:
    """Generate a bcrypt hash for a password."""
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')


def generate_all_secrets(environment: str = 'development') -> dict:
    """Generate all required secrets for the application."""
    # Adjust requirements based on environment
    if environment == 'production':
        key_length = 64
        password_length = 32
        api_key_length = 128
        api_secret_length = 256
    else:
        key_length = 32
        password_length = 16
        api_key_length = 64
        api_secret_length = 128
    
    # Generate secrets
    secrets_dict = {
        'SECRET_KEY': generate_secret_key(key_length),
        'JWT_SECRET_KEY': generate_secret_key(key_length),
        'UI_SECRET_KEY': generate_secret_key(key_length),
        'POSTGRES_PASSWORD': generate_password(password_length),
        'ADMIN_PASSWORD': generate_password(password_length),
        'API_KEY_EXAMPLE': generate_secret_key(api_key_length),
        'API_SECRET_EXAMPLE': generate_secret_key(api_secret_length),
    }
    
    # Generate admin password hash
    secrets_dict['ADMIN_PASSWORD_HASH'] = hash_password(secrets_dict['ADMIN_PASSWORD'])
    
    return secrets_dict


def print_env_format(secrets_dict: dict, environment: str = 'development'):
    """Print secrets in .env file format."""
    print(f"\n# Generated secrets for {environment} environment")
    print("# Copy these values to your .env file")
    print("# " + "=" * 50)
    
    # Database password
    print(f"\n# Database password")
    print(f"POSTGRES_PASSWORD={secrets_dict['POSTGRES_PASSWORD']}")
    
    # Application secrets
    print(f"\n# Application secrets")
    print(f"SECRET_KEY={secrets_dict['SECRET_KEY']}")
    print(f"JWT_SECRET_KEY={secrets_dict['JWT_SECRET_KEY']}")
    print(f"UI_SECRET_KEY={secrets_dict['UI_SECRET_KEY']}")
    
    # Admin configuration
    print(f"\n# Admin configuration")
    print(f"# Admin password: {secrets_dict['ADMIN_PASSWORD']}")
    print(f"ADMIN_PASSWORD_HASH={secrets_dict['ADMIN_PASSWORD_HASH']}")
    
    # Example API credentials
    print(f"\n# Example API credentials (for reference)")
    print(f"# API_KEY={secrets_dict['API_KEY_EXAMPLE']}")
    print(f"# API_SECRET={secrets_dict['API_SECRET_EXAMPLE']}")
    
    # Security note
    print(f"\n# " + "=" * 50)
    print("# IMPORTANT: Keep the admin password secure!")
    print("# The password hash can be stored in .env, but never commit the plain password.")
    print("# " + "=" * 50)


def main():
    parser = argparse.ArgumentParser(description='Generate secure secrets for the Multi-Tenant SaaS Platform')
    parser.add_argument('--environment', '-e', 
                       choices=['development', 'staging', 'production'],
                       default='development',
                       help='Target environment (affects secret strength)')
    parser.add_argument('--secret-key', '-s', 
                       action='store_true',
                       help='Generate only a secret key')
    parser.add_argument('--password', '-p', 
                       action='store_true',
                       help='Generate only a password')
    parser.add_argument('--hash', '-H',
                       metavar='PASSWORD',
                       help='Generate bcrypt hash for a given password')
    parser.add_argument('--length', '-l',
                       type=int,
                       help='Length for secret key or password')
    
    args = parser.parse_args()
    
    # Handle specific generation requests
    if args.hash:
        print(f"Password hash: {hash_password(args.hash)}")
        return
    
    if args.secret_key:
        length = args.length or (64 if args.environment == 'production' else 32)
        print(f"Secret key: {generate_secret_key(length)}")
        return
    
    if args.password:
        length = args.length or (32 if args.environment == 'production' else 16)
        password = generate_password(length)
        print(f"Password: {password}")
        print(f"Password hash: {hash_password(password)}")
        return
    
    # Generate all secrets
    secrets = generate_all_secrets(args.environment)
    print_env_format(secrets, args.environment)


if __name__ == '__main__':
    main()