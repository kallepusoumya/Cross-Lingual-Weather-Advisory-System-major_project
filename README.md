# Cross-Lingual Climatological Advisory Dissemination and Severe Weather Event Identification

## Project Overview
This project is a machine learning-based web application that analyzes text-based weather advisories and identifies the corresponding weather event and its severity.

It helps users classify weather advisory messages into different categories and understand the severity level through an interactive dashboard.

## Problem Statement
Weather advisories are published in different languages and contain important information about severe weather conditions. Manually identifying the event type and severity can be time-consuming.

This project aims to automate the classification of weather advisory text using Natural Language Processing (NLP) and Machine Learning techniques.

## Objectives
- Analyze text-based weather advisories.
- Identify weather event categories.
- Classify advisory severity.
- Support advisory processing in multiple languages.
- Compare different machine learning algorithms.
- Provide an interactive dashboard for predictions and evaluation.

## Technologies Used

**Frontend**
- HTML
- CSS
- JavaScript

**Backend**
- Python
- Flask

**Machine Learning and NLP**
- Scikit-learn
- MPNet
- Random Forest Classifier
- Multinomial Naive Bayes
- Support Vector Classifier (SVC)
- DTCCP (Decision Tree with Cost-Complexity Pruning)

**Database**
- MongoDB

**Additional Integration**
- Gemini API (optional advisory verification and summarization)

## Weather Event Categories
- Cyclone
- Flood
- Heatwave
- Thunderstorm
- Cold Wave

## Severity Categories
- Moderate
- Severe
- Extreme

## Key Features
- Live weather advisory text classification.
- Weather event and severity identification.
- CSV file upload and batch prediction.
- Machine learning model comparison.
- Model evaluation using accuracy, precision, recall and F1-score.
- Interactive dashboard and prediction history.
- Advisory verification and summarization support.

## Dataset
The project uses a sample dataset generated using Python with predefined weather advisory templates and sample weather measurements.

- Total records: 1,500
- Languages represented: 7
- Weather event categories: 5
- Severity categories: 3

The dataset is intended for project development and evaluation; it is not a live meteorological data feed.

## System Workflow
1. User enters a weather advisory or uploads a CSV file.
2. The Flask backend receives the input.
3. Text preprocessing and feature extraction are performed.
4. Machine learning models classify the event type and severity.
5. Optional Gemini API integration supports advisory verification and summarization.
6. Results are displayed on the dashboard and stored in the database.

## Project Structure
```text
Project/
├── web_app.py
├── templates/
├── static/
│   ├── css/
│   └── js/
├── database/
├── models/
├── mongo_db.py
├── Main_Climate_Advisory.py
├── DTCCP.py
├── xai_advisory.py
├── metrics_calculator.py
└── README.md
```

## Installation and Execution

1. Clone the repository:
```bash
git clone YOUR_REPOSITORY_URL
```

2. Open the project folder:
```bash
cd YOUR_PROJECT_FOLDER
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Configure the required environment variables, including the Gemini API key, application secret and MongoDB connection URI.

5. Run the application:
```bash
python web_app.py
```

6. Open the application in your browser:
```text
http://127.0.0.1:5000
```

## Future Enhancements
- Integration with verified real-time meteorological data.
- Improved multilingual model evaluation.
- Deployment on a cloud platform.
- Enhanced security and authentication.

## Disclaimer
This application focuses on classifying weather advisory text. It is an academic project and is not a replacement for official weather forecasts or warnings from meteorological authorities.
