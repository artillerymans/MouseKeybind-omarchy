.PHONY: all test desktop-test
all:
	$(MAKE) -C native

test: all
	/usr/bin/python -m unittest discover -s tests -v

desktop-test: all
	MOUSEKEYBIND_DESKTOP_TEST=1 /usr/bin/python -m unittest discover -s tests -v
	/usr/bin/python tests/desktop_click_test.py
	MOUSEKEYBIND_TEST_ENTRY=1 /usr/bin/python tests/desktop_click_test.py
