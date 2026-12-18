# medibook-8
# MediBook – Clinic Management System

## Overview

MediBook is a clinic management and appointment booking system designed to simplify the process of managing doctors, patients, schedules, and appointments.

The project follows a **Microservices Architecture**, where the system is divided into independent services, each responsible for a specific functionality. The services communicate through RESTful APIs and work together to provide an integrated clinic management solution.

## Features

- **Doctor Management:** Retrieve doctor information, search by specialty, and view doctor availability.
- **Schedule Management:** View available appointment slots, reserve slots, and release reservations.
- **Patient Management:** Patient registration, login, profile management, and visit history.
- **Appointment Management:** Book appointments and retrieve appointment information.
- **Billing Management:** Retrieve available billing plans and manage billing-related operations.
- **Notifications:** Dedicated notification service for handling system notifications.
- **Web Interface:** JSP-based web pages for interacting with the system.

## System Architecture

The system consists of the following main components:

| Component | Responsibility |
|---|---|
| Doctor & Schedule Service | Doctor information and appointment availability |
| Patient Service | Registration, authentication, profiles, and visits |
| Appointment Service | Appointment booking and retrieval |
| Billing Service | Billing plans and billing operations |
| Notification Service | Notifications management |
| Web Application | User interface and interaction with services |
| Database | Data storage and management |

## Technologies Used

- **Backend:** Python, Flask, Java
- **Frontend:** JSP, HTML, CSS
- **Database:** MySQL 8.0
- **Architecture:** Microservices
- **Communication:** RESTful APIs, HTTP, JSON
- **API Testing:** REST Client, Postman
- **Development Tools:** Visual Studio Code, MySQL Workbench, Git, GitHub

## Project Structure

```text
medibook-8/
│
├── database/       # Database scripts and sample data
│
├── postman/        # API testing collections
│
├── services/      # Backend microservices
│
├── tools/          # Supporting tools and utilities
│
├── webapp/         # JSP web application
│
└── README.md
```

## Prerequisites

Before running the project, make sure you have installed:

- Python
- Java Development Kit (JDK)
- MySQL Server 8.0
- MySQL Workbench
- Visual Studio Code

## Getting Started

1. Clone the repository:

   ```bash
   git clone https://github.com/MonicaRafaat13/medibook-8.git
   ```

2. Navigate to the project directory:

   ```bash
   cd medibook-8
   ```

3. Set up the MySQL database using the SQL scripts available in the `database` folder.

4. Configure the database connection settings for each service.

5. Install the required Python dependencies.

6. Configure and run the backend services using their respective configurations.

7. Deploy and run the web application using the appropriate Java web server.

## API Testing

The backend services expose RESTful API endpoints that can be tested using Postman or the VS Code REST Client.

API testing resources are available in the `postman` directory.

## Team Members

This project was developed by a team of six students, with each member responsible for a specific component of the system.

| Name | Student ID | Responsibility |
|---|---|---|
| Monica Rafaat Adeb | 20230430 | Doctor & Schedule Service |
| Marym Ali Abdelkarim | 20230396 | Patient Service |
| Nagham Sabry Ahmed | 20230443 | Notification Service |
| Sara Karam Said | 20230167 | Appointment Service |
| Fatma Abd Elnaser | 20230281 | Billing Service |
| Malk Ahmed Fouad | 20230414 | Frontend (JSP Pages) |


## Project Objective

The main objective of MediBook is to build a modular and scalable clinic management system that demonstrates the practical implementation of Microservices Architecture, RESTful API development, database integration, and web application development.
