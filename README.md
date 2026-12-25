# Analytics-Engineering-Project
This repository contains a data pipeline for loan data. The pipeline explores, cleans, and joins tables to make them business-ready as it moves from the bronze to the gold layer, following the medallion architecture. 

## Business Questions Addressed
1. How does loan activity vary across branches, and what trends appear through the year?
2. For each branch, how many items are still out on loan, and which branch is at the highest risk of having to replace items?
3. How do late returns vary across branches, and how much has each branch charged in fines?

## Data Layers
| Layer | What it holds |
|---|---|
| Bronze | Raw data with the source file and load time |
| Silver | Cleaned data that was tested multiple times |
| Gold | An aggregated table to answer the business questions |

## Files in the Repository
1. 5810228.ipynb - The data pipeline that cleans, tests, and aggregates the data
2. config.py - The configurations used throughout the pipeline
3. testing.py - Functions used to check the data
4. data/raw - The raw data files
5. datalake - Store used to maintain the bronze, silver, and gold data layers

## AI used
Claude was used to support writing and debugging the code. All the outputs from the AI were thoroughly checked before adding them
