# RMPScheduler@SJSU

Authors: Scott Du and Karma Balakrishnan

## Project Description

RMPScheduler@SJSU is a website that takes the user's preferred classes for next semester and uses ratings from ratemyprofessors.com to generate a schedule of the user's choosing. The website will use San Jose State University's class schedule to see which professors are teaching the requested classes. Using reviews from ratemyprofessors.com, the website will rank the best matched professors to take. The website will then generate a variety of different schedules based on times, professor ratings, and tags. Users can select their preferences on what tags professors were assigned. In addition, the generated schedules will give a small description of each professor and how many reviews they have.

## Project Outline

- The website will be a stateless interface where the user can input their preferred classes, categories, and time blocks. 

- On the left side of the website, there will be a class list for the user to input. For each class, the user will need to give the class subject and class code. There will be buttons to add more or delete classes from the current list. The maximum allowed number of classes will be 8. If the class does not exist, a warning will be given stating that the requested class is not offered. 

- On the right side of the website, there will be a preferences column where the user can choose their preferred semester, add which tags they want the professors to have or avoid, and any time blocks where they cannot make it. 

- On the bottom, there will be a submit button, which the user will click to generate the schedules.

- To display the schedules, it will generate the schedules as a list containing information like the class name, time, professor, open seats, and room.

### Data Collection and Storage Plan (Scott Du)

- Webscraping packages : Requests and BeautifulSoup
- Check which semester schedules are available by link and store it.
- After the user inputs their classes, scrape the class schedule itself and find the available professors. If the class does not exist, throw an error.
- Search on rate my professor for that specific professor in sjsu.
  - Grab their rating, the amount of reviews, and compile the tags.

### Data Analysis and Visualization Plan (Karma Balakrishnan)

- Flask (subject to change) to create website
- First remove, any classes that do not work with the user's time blocks.
- Remove any professors with undesired tags.
- Find the highest rated professor of all the given professors, choose the class time with the least interferences with other classes.
- If the user requested multiple schedules, start with a different class.
- Redirect to another page, and display the schedules as lists. Provide a small description of each professor and how many reviews they have.

## Installation and Setup
 
### 1. Clone the repository
 
```bash
git clone https://github.com/scott-dudu/RMPScheduler.git
cd RMPScheduler
```

### 2. Create environment and activate it (we used conda)

```bash
conda create --name RMPScheduler
```
```bash
conda activate RMPScheduler
```
 
### 3. Install dependencies
 
Install everything from `requirements.txt`:
 
```bash
pip install -r requirements.txt
```
 
Or install each package individually:
 
```bash
pip install flask
pip install requests
pip install beautifulsoup4
pip install playwright
```
 
Then install the browsers and system dependencies that Playwright needs:
 
```bash
playwright install --with-deps
```
 
### 3. Run the program
 
```bash
python -m flask --app main run
```
 
Open the local link shown in the terminal (by default, http://127.0.0.1:5000). If port 5000 is already in use, use another port.
```bash
python -m flask --app main run --port=5001
```
 
## Usage
 
### 1. Choose a semester
 
Select the semester to generate schedules for from the drop-down menu, then click **Submit**.  (For testing purposes, Spring is recommended since it has more courses)
 
<img src="images/choose_sem.png" alt="Screenshot showing how to choose a semester">
 
### 2. Enter your preferences
 
| Input | How to enter it |
| --- | --- |
| **Classes** | Subject acronym (e.g. `CS`, `PHIL`) and class code (e.g. `122`, `46A`). Not case-sensitive. |
| **Tags** | Select a tag from the drop-down menu and click **+** to add it. Click **x** to remove it. |
| **Unavailable times** | Use 24-hour time in the format `Day HH:MM-HH:MM` and click **+** to add it. Click **x** to remove it. |
| **Number of schedules** | Select from 1 to 4 in the drop-down menu. |
 
When you're ready, click **Generate Schedule**.
 
<img src="images/input_info.png" alt="Screenshot showing example classes and time blocks">
 
### 3. View your schedules
 
Generation takes a few seconds. The results page lists each recommended schedule, including the following for every class:
 
- Section
- Time
- Mode
- Professor
- Professor statistics
 
<img src="images/results.png" alt="Screenshot showing page of listed schedules, professors, and statistics">
 
## Troubleshooting
 
An error page appears if:
 
- No classes are found
- A time block is entered in the wrong format
- No schedule can be built from the listed classes and time blocks
 
<img src="images/error.png" alt="Screenshot showing page with error">
 
