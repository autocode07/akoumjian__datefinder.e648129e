import copy
import logging
import regex as re
from dateutil import tz, parser

from .constants import REPLACEMENTS, TIMEZONE_REPLACEMENTS, STRIP_CHARS, DATE_REGEX, RANGE_REGEX

logger = logging.getLogger('datefinder')


class DateFinder(object):
    """
    Locates dates in a text
    """

    def __init__(self, base_date=None):
        """TODO: Implement this function"""
        self.base_date = base_date

    def find_dates(self, text, source=False, index=False, strict=False):
        """TODO: Implement this function"""
        for date_string, indices, captures in self.extract_date_strings(text, strict=strict):
            try:
                datetime_obj = self.parse_date_string(date_string, captures)
                if datetime_obj:
                    if source and index:
                        yield (datetime_obj, date_string, indices)
                    elif source:
                        yield (datetime_obj, date_string)
                    elif index:
                        yield (datetime_obj, indices)
                    else:
                        yield datetime_obj
            except (ValueError, TypeError):
                # Skip invalid dates
                continue

    def _find_and_replace(self, date_string, captures):
        """
        :warning: when multiple tz matches exist the last sorted capture will trump
        :param date_string:
        :return: date_string, tz_string
        """
        # Get timezone captures
        timezones = captures.get('timezones', [])
        
        if not timezones:
            return date_string, None
            
        # Find and replace timezone strings
        tz_string = self._pop_tz_string(timezones)
        
        if tz_string:
            # Replace timezone in date string using TIMEZONE_REPLACEMENTS
            for original_tz, replacement in TIMEZONE_REPLACEMENTS.items():
                if original_tz.lower() in tz_string.lower():
                    date_string = date_string.replace(tz_string, replacement)
                    return date_string, tz_string
            
            # If no replacement found, remove the timezone from date string
            date_string = date_string.replace(tz_string, '').strip()
        
        return date_string, tz_string

    def _pop_tz_string(self, list_of_timezones):
        """TODO: Implement this function"""
        if not list_of_timezones:
            return None
        
        # Sort and return the last one (as per warning in _find_and_replace)
        sorted_timezones = sorted(list_of_timezones)
        return sorted_timezones[-1] if sorted_timezones else None

    def _add_tzinfo(self, datetime_obj, tz_string):
        """
        take a naive datetime and add dateutil.tz.tzinfo object

        :param datetime_obj: naive datetime object
        :return: datetime object with tzinfo
        """
        if not tz_string or datetime_obj.tzinfo is not None:
            return datetime_obj
        
        try:
            # Try to parse timezone string
            timezone = tz.gettz(tz_string)
            if timezone:
                return datetime_obj.replace(tzinfo=timezone)
        except:
            pass
        
        return datetime_obj

    def parse_date_string(self, date_string, captures):
        """TODO: Implement this function"""
        # Apply replacements from REPLACEMENTS constant
        original_string = date_string
        for replacement in REPLACEMENTS:
            date_string = replacement.sub('', date_string)
        
        # Handle timezone
        date_string, tz_string = self._find_and_replace(date_string, captures)
        
        try:
            # Use dateutil parser to parse the date string
            datetime_obj = parser.parse(date_string, default=self.base_date, fuzzy=True)
            
            # Add timezone info if available
            if tz_string:
                datetime_obj = self._add_tzinfo(datetime_obj, tz_string)
            
            return datetime_obj
        except (ValueError, TypeError, parser.ParserError):
            return None

    def extract_date_strings(self, text, strict=False):
        """
        Scans text for possible datetime strings and extracts them
        :param strict: Strict mode will only return dates sourced with day, month, and year
        """
        # Try to find ranges first
        range_strings = list()
        found_range = False
        for range_match in RANGE_REGEX.finditer(text):
            # Parse datetime 1 and datetime 2 recursively
            range_captures = range_match.capturesdict()
            dt1 = range_captures.get("dt1", [])
            dt2 = range_captures.get("dt2", [])

            for dt1_str in dt1:
                range_strings.extend(self.extract_date_strings(dt1_str, strict=strict))

            for dt2_str in dt2:
                range_strings.extend(self.extract_date_strings(dt2_str, strict=strict))
            
            found_range = True

        for range_string in range_strings:
            yield range_string
        
        # Try to match regular datetimes if no ranges have been found
        if not found_range:
            for match in DATE_REGEX.finditer(text):
                match_str = match.group(0)
                indices = match.span(0)

                ## Get individual group matches
                captures = match.capturesdict()
                # time = captures.get('time')
                digits = captures.get('digits')
                # digits_modifiers = captures.get('digits_modifiers')
                # days = captures.get('days')
                months = captures.get('months')
                # timezones = captures.get('timezones')
                # delimiters = captures.get('delimiters')
                # time_periods = captures.get('time_periods')
                # extra_tokens = captures.get('extra_tokens')

                if strict:
                    complete = False
                    if len(digits) == 3:  # 12-05-2015
                        complete = True
                    elif (len(months) == 1) and (len(digits) == 2):  # 19 February 2013 year 09:10
                        complete = True

                    if not complete:
                        continue

                ## sanitize date string
                ## replace unhelpful whitespace characters with single whitespace
                match_str = re.sub(r'[\n\t\s\xa0]+', ' ', match_str)
                match_str = match_str.strip(STRIP_CHARS)

                ## Save sanitized source string
                yield match_str, indices, captures


def find_dates(
    text,
    source=False,
    index=False,
    strict=False,
    base_date=None
    ):
    """
    Extract datetime strings from text

    :param text:
        A string that contains one or more natural language or literal
        datetime strings
    :type text: str|unicode
    :param source:
        Return the original string segment
    :type source: boolean
    :param index:
        Return the indices where the datetime string was located in text
    :type index: boolean
    :param strict:
        Only return datetimes with complete date information. For example:
        `July 2016` of `Monday` will not return datetimes.
        `May 16, 2015` will return datetimes.
    :type strict: boolean
    :param base_date:
        Set a default base datetime when parsing incomplete dates
    :type base_date: datetime

    :return: Returns a generator that produces :mod:`datetime.datetime` objects,
        or a tuple with the source text and index, if requested
    """
    date_finder = DateFinder(base_date=base_date)
    return date_finder.find_dates(text, source=source, index=index, strict=strict)
