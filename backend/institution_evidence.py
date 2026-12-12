"""Validate institution identity before academic evidence is used."""


def validate_institution_evidence(docs, institution_id):
    if not isinstance(institution_id, str) or not institution_id.strip():
        raise ValueError("Invalid institution identity.")

    if not isinstance(docs, list):
        raise ValueError("Invalid academic evidence collection.")

    for index, doc in enumerate(docs, start=1):
        if not isinstance(doc, dict):
            raise ValueError(f"Invalid evidence record: {index}")

        if doc.get("institution_id") != institution_id:
            raise ValueError(
                f"Evidence institution mismatch: record {index}"
            )

        catalog = doc.get("catalog_record")

        if catalog is not None:
            if not isinstance(catalog, dict):
                raise ValueError("Invalid nested catalog record.")

            if catalog.get("institution_id") != institution_id:
                raise ValueError(
                    "Nested catalog institution mismatch."
                )

        verification = doc.get("prerequisite_verification")

        if verification is not None:
            if not isinstance(verification, dict):
                raise ValueError(
                    "Invalid prerequisite verification record."
                )

            if verification.get("status") == "verified":
                if verification.get("institution_id") != institution_id:
                    raise ValueError(
                        "Verified prerequisite institution mismatch."
                    )

        courses = doc.get("courses")

        if isinstance(courses, list):
            for course in courses:
                if isinstance(course, dict):
                    if (
                        "institution_id" in course
                        and course["institution_id"] != institution_id
                    ):
                        raise ValueError(
                            "Catalog course institution mismatch."
                        )

    return docs
