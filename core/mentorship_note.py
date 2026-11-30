MENTORSHIP_NOTE = (
    'Volkan’a Sor butonunu zamanında ve planlı bir şekilde kullanın. '
    'Birebir çalışma fırsatlarından yararlanın.'
)


def with_mentorship_note(description):
    if MENTORSHIP_NOTE in description:
        return description
    return '\n\n'.join(filter(None, (description.rstrip(), MENTORSHIP_NOTE)))
