"""Reusable database connections for MySQL, MongoDB and PostgreSQL."""

import mysql.connector
import psycopg2
from pymongo import MongoClient

import config


def get_mysql_connection():
    """Open a connection to the MySQL operational database."""
    return mysql.connector.connect(**config.MYSQL)


def get_mongo_db():
    """Return the MongoDB database that holds the feedback collections."""
    client = MongoClient(config.MONGO_URI)
    return client[config.MONGO_DB]


def get_postgres_connection():
    """Open a read-write connection to the PostgreSQL warehouse (ETL and setup only)."""
    return psycopg2.connect(**config.POSTGRES)


def get_readonly_connection():
    """Open the read-only warehouse connection used for Llama-written SQL."""
    connection = psycopg2.connect(**config.POSTGRES_READONLY)
    connection.set_session(readonly=True, autocommit=True)
    return connection
