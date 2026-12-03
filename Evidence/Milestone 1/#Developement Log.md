# Developement Log

| Date | Activity | Problems/Solutions | Verification |
|------|----------|--------------------|--------------|
| 11/18/26 | Configure Docker, Redis and PostgreSQL| N/A | Verified Connection between Database and Redis through the Docker |
| 11/23/26 | Create API Endpoints and Web Page | Flask Connectivity Issues with Port 5000. Solved through setting environment specifics | Pushed test data between the API and webpage | 
| 11/23/26 | Implemented Redis Stream, Collector, API, and Processor | N/A | Pushed test data through the entire pipeline |
| 11/23/26 | Implement System testing | Redis stream issues with duplication requests | Verified that requests would be denied  |
| 11/24/26 | Implement data specificity with requests of reservations | Had to rebuild a few database functions and tables | Checked tables and functions to make sure they worked and had the correct data |
| 12/1/26 | Implement request cancellation | The system needed to allow for cancelling request | Ran tests after a user had registered for an event where they also removed their request. Double checked with the database and the stream |
| 12/2/26 | Implement room change and notification system | The system needed to allow for room changes | Ran tests after a user had registered for an event where the events room was changed. Checked the stream id throughout the stream and confirmed that the notifications were pushed |