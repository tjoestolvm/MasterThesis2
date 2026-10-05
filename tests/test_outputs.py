from aquaculture_model.outputs import organise_output


def test_output_reorganisation_replaces_named_details_preserves_other_files(tmp_path):
    (tmp_path/'details').mkdir()
    (tmp_path/'details/weekly_results.csv').write_text('old')
    (tmp_path/'weekly_results.csv').write_text('new')
    (tmp_path/'cycle_summary.csv').write_text('summary')
    (tmp_path/'notes.txt').write_text('user notes')
    organise_output(tmp_path,'operational')
    organise_output(tmp_path,'operational')
    assert (tmp_path/'details/weekly_results.csv').read_text()=='new'
    assert not (tmp_path/'weekly_results.csv').exists()
    assert (tmp_path/'cycle_summary.csv').read_text()=='summary'
    assert (tmp_path/'notes.txt').read_text()=='user notes'
