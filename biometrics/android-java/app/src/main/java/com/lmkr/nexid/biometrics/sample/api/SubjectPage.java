package com.lmkr.nexid.biometrics.sample.api;

import java.util.List;

/** One page of GET /v1/biometrics/subjects, newest first. */
public final class SubjectPage {
    public List<Subject> items;
    public int total;
    public int skip;
    public int take;
}
