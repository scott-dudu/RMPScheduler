
from flask import Flask, render_template, request, redirect, url_for, session

import os

from types import SimpleNamespace
from dataclasses import dataclass

from data_collection import (
    Collector,
    Course,
    Request,
    Semester,
    TimeBlock,
    Day,
    SemesterNotFoundError,
    CoursesNotFoundError,
    SectionsNotFoundError
)

from schedule_generator import generate_schedules, ScheduleConflictError

from playwright.sync_api import (
    Error as PlaywrightError,
    TimeoutError as PlaywrightTimeoutError
)

import requests

app = Flask(__name__)

app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY"
) or os.urandom(32)


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/scheduler", methods=["POST"])
def scheduler():
    semester = request.form.get("semester")

    return redirect(
        url_for("show_scheduler", semester=semester)
    )


@app.route("/show_scheduler")
def show_scheduler():

    semester = request.args.get("semester")

    previous_data = {}

    if request.args.get("restore") == "1":

        previous_data = session.get(
            "last_schedule", {}
        )

        semester = previous_data.get(
            "semester", semester
        )

    return render_template(
        "scheduler.html",
        semester=semester,
        previous_data=previous_data
    )


def parse_timeblocks(time_blocks):
    parsed_blocks = []

    for block in time_blocks:
        try:
            day_text, times = block.strip().split(maxsplit=1)
            start, end = times.split("-")

            timeblock = TimeBlock(
                day=Day(day_text.capitalize()),
                start_time=start.strip(),
                end_time=end.strip()
            )

            parsed_blocks.append(timeblock)

        except (ValueError, TypeError) as error:
            raise ValueError(
                f"Invalid time block: {block}. "
                "Use the format Monday 09:00-11:00. "
                f"Details: {error}"
            ) from error

    return parsed_blocks


def display_error(semester, message, status_code=400):
    return render_template(
        "results.html",
        semester=semester,
        error=message
    ), status_code


@dataclass(frozen=True)
class DisplayCourse:
    course_dept: str
    course_num: str

    def __str__(self):
        return f"{self.course_dept} {self.course_num}"

@app.route("/generate-schedule", methods=["POST"])
def generate_schedule():

    semester = request.form.get("semester", "")

    subjects = request.form.getlist("subject")
    class_numbers = request.form.getlist("class_number")

    tags = request.form.getlist("tags")
    time_blocks = request.form.getlist("time_blocks")

    session["last_schedule"] = {
        "semester": semester,
        "subjects": subjects,
        "class_numbers": class_numbers,
        "tags": tags,
        "time_blocks": time_blocks,
        "max_schedules": request.form.get(
            "max_schedules", "4"
        )
    }

    # Normalize tags and remove duplicates.
    tags = list(dict.fromkeys(
        tag.strip().upper()
        for tag in tags
        if tag.strip()
    ))

    try:

        # Validate number of schedules.
        max_schedules = int(
            request.form.get("max_schedules", 4)
        )

        if not 1 <= max_schedules <= 4:
            raise ValueError(
                "Select between 1 and 4 schedules."
            )

        # Validate number of courses.
        if not 1 <= len(subjects) <= 8:
            raise ValueError(
                "Select between 1 and 8 classes."
            )

        if len(subjects) != len(class_numbers):
            raise ValueError(
                "Invalid class information."
            )

        # Validate semester.
        if not semester.strip():
            raise ValueError(
                "Please select a semester."
            )

        semester_name, year = semester.split()

        semester_enum = Semester(
            semester_name.capitalize()
        )

        year = int(year)

        # Create Course objects.
        courses = []

        for subject, number in zip(
            subjects, class_numbers
        ):
            course = Course(
                course_dept=subject.strip().upper(),
                course_num=number.strip().upper()
            )

            courses.append(course)

        if len(set(courses)) != len(courses):
            raise ValueError(
                "Please remove duplicate courses."
            )

        # Convert time blocks into TimeBlock objects.
        parsed_timeblocks = parse_timeblocks(time_blocks)

        # Create the Request object.
        schedule_request = Request(
            semester=semester_enum,
            year=year,
            courses=courses,
            timeblocks=parsed_timeblocks
        )

    except (ValueError, TypeError) as error:
        return display_error(
            semester,
            str(error)
        )

    try:

        # Retrieve class sections and professor data.
        collector = Collector()

        collection_request = Request(
    semester=semester_enum,
    year=year,
    courses=courses,
    timeblocks=[]
)

        response = collector.get_professor_data(
            collection_request
        )

        response = type(response)(
            request=schedule_request,
            results=response.results
        )

        # Generate schedules.
        schedules = generate_schedules(
            response,
            tags,
            max_schedules
        )

        if not schedules:
            return display_error(
                semester,
                "No valid schedules could be generated. "
                "Try removing time blocks or changing courses.",
                422
            )
        
        for schedule in schedules:

            formatted_sections = {}

            for course, combination in schedule["sections"].items():

                for section in combination:

                    display_number = course.course_num

                    if len(combination) > 1:
                        display_number += f" ({section.section_type})"

                    display_course = DisplayCourse(
                        course_dept=course.course_dept,
                        course_num=display_number
                    )

                    formatted_sections[display_course] = section

            schedule["sections"] = formatted_sections

        return render_template(
            "results.html",
            semester=semester,
            classes=courses,
            tags=tags,
            time_blocks=time_blocks,
            max_schedules=max_schedules,
            schedules=schedules
        )
    
    except ScheduleConflictError as error:
        return display_error(
            semester,
            str(error),
            422
        )

    # Semester does not exist or has not been published.
    except SemesterNotFoundError as error:
        return display_error(
            semester,
            str(error),
            404
        )

    # One or more courses could not be found.
    except CoursesNotFoundError as error:
        return display_error(
            semester,
            str(error),
            404
        )

    # No sections satisfy the requested time blocks.
    except SectionsNotFoundError as error:
        return display_error(
            semester,
            str(error),
            422
        )

    # Requests timeout.
    except requests.exceptions.Timeout:
        app.logger.exception("Network request timed out")

        return display_error(
            semester,
            "The external website took too long to respond. "
            "Please try again.",
            504
        )

    # Other network or HTTP errors.
    except requests.exceptions.RequestException:
        app.logger.exception("Network request failed")

        return display_error(
            semester,
            "Unable to retrieve information from "
            "an external website.",
            502
        )

    # Playwright timeout.
    except PlaywrightTimeoutError:
        app.logger.exception("Playwright timed out")

        return display_error(
            semester,
            "The class or professor information "
            "took too long to load. Please try again.",
            504
        )

    # Other Playwright errors.
    except PlaywrightError:
        app.logger.exception("Playwright error")

        return display_error(
            semester,
            "Unable to retrieve class or professor information.",
            502
        )

    except ValueError as error:

        app.logger.exception("Invalid data value")

        if "is not a valid ClassMode" in str(error):
            return display_error(
                semester,
                f"Unsupported class instruction mode: {error}",
                500
            )

        return display_error(
            semester,
            f"ValueError: {error}",
            500
        )

    except (TypeError, AttributeError, KeyError, IndexError) as error:

        app.logger.exception("Data processing error")

        return display_error(
            semester,
            f"{type(error).__name__}: {error}",
            500
        )

    except Exception as error:

        app.logger.exception("Unexpected scheduling error")

        return display_error(
            semester,
            f"{type(error).__name__}: {error}",
            500
        )


if __name__ == "__main__":
    app.run(debug=True, port=5001)
