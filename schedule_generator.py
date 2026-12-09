
from data_collection import TimeBlock, Day

class ScheduleConflictError(Exception):
    pass


def get_section_score(section, preferred_tags):

    preferred_tags = {
        tag.strip().upper()
        for tag in preferred_tags
    }

    tag_score = 0
    quality_score = 0

    for professor in section.professors:

        rating = professor.rating

        # Professor was not found on RMP.
        if rating is None:
            continue

        professor_tags = {
            tag.strip().upper()
            for tag in rating.tags
        }

        matching_tags = preferred_tags.intersection(
            professor_tags
        )

        tag_score += len(matching_tags)

        # Ignore ratings with a value of "N/A".
        if isinstance(rating.quality, (int, float)):
            quality_score += rating.quality

    num_professors = max(len(section.professors), 1)

    return (
        tag_score / num_professors,
        quality_score / num_professors
    )


def get_meeting_blocks(section):
    """
    Convert a section's class times into TimeBlock objects.
    """

    class_time = section.class_time
    blocks = []

    if len(class_time.start_time) != len(class_time.end_time):
        raise ValueError("Mismatched class meeting times.")

    for day in set(class_time.days):

        if day == Day.TBA:
            continue

        for start, end in zip(
            class_time.start_time,
            class_time.end_time
        ):

            if not start or not end:
                continue

            if "TBA" in (start, end):
                continue

            blocks.append(
                TimeBlock(day, start, end)
            )

    return blocks


def sections_overlap(section1, section2):

    blocks1 = get_meeting_blocks(section1)
    blocks2 = get_meeting_blocks(section2)

    for block1 in blocks1:
        for block2 in blocks2:

            if block1.overlap(
                block2.day,
                block2.start_time,
                block2.end_time
            ):
                return True

    return False

def same_professor(lecture, lab):

    unknown_names = {
        "staff",
        "tba",
        "tbd",
        "unknown",
        "to be announced",
        "to be determined",
        ""
    }

    lecture_professors = {
        " ".join(professor.name.lower().split())
        for professor in lecture.professors
    } - unknown_names

    lab_professors = {
        " ".join(professor.name.lower().split())
        for professor in lab.professors
    } - unknown_names

    # Allow labs with unassigned professors.
    if not lab_professors:
        return True

    # Otherwise, require a matching professor.
    return bool(
        lecture_professors.intersection(lab_professors)
    )

def get_section_combinations(sections):

    lectures = [
        section for section in sections
        if section.section_type == "LEC"
    ]

    labs = [
        section for section in sections
        if section.section_type == "LAB"
    ]

    # Course does not require a separate lab.
    if not labs:
        return [[section] for section in sections]

    combinations = []

    for lecture in lectures:
        for lab in labs:

            # Lecture and lab must have the same professor.
            if not same_professor(lecture, lab):
                continue

            # Lecture and lab must not overlap.
            if sections_overlap(lecture, lab):
                continue

            combinations.append([lecture, lab])

    return combinations


def generate_schedules(response, preferred_tags, max_schedules):

    if not isinstance(max_schedules, int):
        raise TypeError(
            "Maximum schedules must be an integer."
        )

    if not 1 <= max_schedules <= 4:
        raise ValueError(
            "Maximum schedules must be between 1 and 4."
        )

    if response is None:
        raise ValueError(
            "No response was received from the collector."
        )

    courses = list(response.request.courses)

    if not courses:
        return []

    # Check that every requested course has sections.
    for course in courses:
        if not response.results.get(course):
            return []

    # Process courses with fewer sections first.
    courses.sort(
        key=lambda course: len(response.results[course])
    )

    preferred_tags = {
        tag.strip().upper()
        for tag in preferred_tags
    }

    best_schedules = []
    ranked_sections = {}
    seen_schedules = set()
    conflicting_courses = set()

    # Calculate each combination's score once.
    for course in courses:

        ranked_sections[course] = []

        combinations = get_section_combinations(
            response.results[course]
        )

        if not combinations:
            raise ScheduleConflictError(
                f"{course} has no compatible lecture-lab combinations."
            )

        for combination in combinations:

            score = get_section_score(
                combination[0],
                preferred_tags
            )

            blocks = []

            for section in combination:
                blocks.extend(get_meeting_blocks(section))

            # Check blocked times.
            violates_timeblock = any(
                blocked.overlap(
                    meeting.day,
                    meeting.start_time,
                    meeting.end_time
                )
                for blocked in response.request.timeblocks
                for meeting in blocks
            )

            if violates_timeblock:
                continue

            ranked_sections[course].append(
                (combination, score, blocks)
            )

        if not ranked_sections[course]:
            raise ScheduleConflictError(
                f"All available section combinations for {course} "
                "conflict with your blocked times."
            )

        ranked_sections[course].sort(
            key=lambda item: item[1],
            reverse=True
        )

    # Calculate the highest possible remaining score.
    remaining_scores = [(0, 0)] * (len(courses) + 1)

    for index in range(len(courses) - 1, -1, -1):

        best_score = ranked_sections[courses[index]][0][1]

        remaining_scores[index] = (
            best_score[0] + remaining_scores[index + 1][0],
            best_score[1] + remaining_scores[index + 1][1]
        )

    def get_schedule_key(schedule):

        return tuple(sorted(
            (
                course.course_dept,
                course.course_num,
                section.section_type,
                section.section_num
            )
            for course, combination in schedule.items()
            for section in combination
        ))

    def backtrack(index, current_schedule,
                  current_blocks, tag_score, quality_score):

        # Stop exploring combinations that cannot improve
        # the current best schedules.
        if len(best_schedules) == max_schedules:

            possible_score = (
                tag_score + remaining_scores[index][0],
                (
                    quality_score
                    + remaining_scores[index][1]
                ) / len(courses)
            )

            worst_schedule = best_schedules[-1]

            worst_score = (
                worst_schedule["tag_score"],
                worst_schedule["average_rating"]
            )

            if possible_score < worst_score:
                return

        # All courses have been scheduled.
        if index == len(courses):
            schedule_key = get_schedule_key(current_schedule)

            if schedule_key in seen_schedules:
                return

            seen_schedules.add(schedule_key)

            schedule = {
                "sections": current_schedule.copy(),
                "tag_score": tag_score,
                "average_rating": quality_score / len(courses)
            }

            best_schedules.append(schedule)

            best_schedules.sort(
                key=lambda schedule: (
                    schedule["tag_score"],
                    schedule["average_rating"]
                ),
                reverse=True
            )

            if len(best_schedules) > max_schedules:
                best_schedules.pop()

            return

        course = courses[index]

        for combination, score, blocks in ranked_sections[course]:

            conflict = any(
                existing.overlap(
                    block.day,
                    block.start_time,
                    block.end_time
                )
                for existing in current_blocks
                for block in blocks
            )

            if conflict:
                for existing_course, existing_combination in current_schedule.items():

                    if any(
                        sections_overlap(existing_section, new_section)
                        for existing_section in existing_combination
                        for new_section in combination
                    ):

                        pair = tuple(sorted([
                            str(existing_course),
                            str(course)
                        ]))

                        conflicting_courses.add(pair)

                continue

            current_schedule[course] = combination

            backtrack(
                index + 1,
                current_schedule,
                current_blocks + blocks,
                tag_score + score[0],
                quality_score + score[1]
            )

            del current_schedule[course]

    backtrack(0, {}, [], 0, 0)

    if not best_schedules and conflicting_courses:

        conflict_details = "\n".join(
            f"{course1} and {course2}"
            for course1, course2 in sorted(conflicting_courses)
        )

        raise ScheduleConflictError(
            "No valid schedules could be generated.\n\n"
            "Conflicting course combinations encountered:\n"
            f"{conflict_details}\n\n"
            "Try changing your courses or removing time blocks."
        )

    return best_schedules