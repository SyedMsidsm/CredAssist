from scripts.check_secrets import find_keys


def test_finds_keys():
    assert find_keys("x = 'pt_live_" + "a" * 20 + "'")
    assert find_keys("ADAPTION_API_KEY=" + "abc123")
    assert find_keys("ADAPTION_API_KEY=\n") == []


def test_finds_database_passwords_but_not_local_ones():
    assert find_keys("postgresql://user:" + "s3cretpw@db.example.net/app")
    assert find_keys("postgresql://postgres:postgres@localhost:5432/test") == []
