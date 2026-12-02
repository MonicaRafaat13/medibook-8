from flask import Flask, jsonify, request
import mysql.connector
from mysql.connector import Error
from datetime import datatime, data, time, timedelta
from config import DB_CONFIG, PORT, TEAM_NUMBER

app = Flask(__name__)


