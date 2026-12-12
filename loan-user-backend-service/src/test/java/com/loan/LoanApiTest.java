package com.loan;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.context.WebApplicationContext;

import static org.springframework.http.MediaType.APPLICATION_JSON;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@Transactional
class LoanApiTest {
    private MockMvc api;
    private static final String LOANS = "/api/loans";
    private static final String LOAN = """
            {"loanNumber":"%s","amount":2500,"interestRate":4.5,"term":12,
             "startDate":"%s","status":"ACTIVE","userId":1}
            """;

    @BeforeEach
    void setup(@Autowired WebApplicationContext context) {
        api = MockMvcBuilders.webAppContextSetup(context).build();
    }

    @Test
    void acceptsBrowserDatesAndPreservesTimestamps() throws Exception {
        api.perform(post(LOANS).contentType(APPLICATION_JSON).content(LOAN.formatted("Demo-100", "2026-01-01")))
                .andExpect(status().isOk()).andExpect(jsonPath("$.loanNumber").value("Demo-100"))
                .andExpect(jsonPath("$.startDate").value("2026-01-01T00:00:00"));
        api.perform(put(LOANS + "/1").contentType(APPLICATION_JSON)
                        .content(LOAN.formatted("Demo-200", "2026-02-01T12:30:45")))
                .andExpect(status().isOk());
        api.perform(get(LOANS + "/1")).andExpect(jsonPath("$.loanNumber").value("Demo-200"))
                .andExpect(jsonPath("$.startDate").value("2026-02-01T12:30:45"));
        api.perform(post(LOANS).contentType(APPLICATION_JSON).content(LOAN.formatted("Bad", "2026-02-30")))
                .andExpect(status().isBadRequest());
        api.perform(post(LOANS).contentType(APPLICATION_JSON).content(LOAN.formatted("Demo-100", "2026-03-01")))
                .andExpect(status().isConflict());
    }

    @Test
    void checksExistenceAndCountsByStatus() throws Exception {
        api.perform(get(LOANS + "/exists/1")).andExpect(content().string("true"));
        api.perform(get(LOANS + "/exists/99999")).andExpect(content().string("false"));
        api.perform(get(LOANS + "/user/2/has-loans")).andExpect(jsonPath("$.activeLoans").value(1))
                .andExpect(jsonPath("$.pendingLoans").value(1));
    }

    @Test
    void validatesEveryLoanBeforeChangingOwnership() throws Exception {
        String request = """
                {"fromUsername":"ALEX","toUsername":"LINDA","loanIds":%s}
                """;
        api.perform(post(LOANS + "/transfer").contentType(APPLICATION_JSON).content(request.formatted("[1,99999]")))
                .andExpect(status().isNotFound());
        api.perform(post(LOANS + "/transfer").contentType(APPLICATION_JSON).content(request.formatted("[1,3]")))
                .andExpect(status().isConflict());
        api.perform(get(LOANS + "/1")).andExpect(jsonPath("$.username").value("ALEX"));
        api.perform(post(LOANS + "/transfer").contentType(APPLICATION_JSON).content(request.formatted("[1]")))
                .andExpect(status().isOk());
        api.perform(get(LOANS + "/1")).andExpect(jsonPath("$.username").value("LINDA"));
    }

    @Test
    void rechecksChatbotSourceStatusAtTransferTime() throws Exception {
        api.perform(post(LOANS + "/transfer").contentType(APPLICATION_JSON).content("""
                {"fromUsername":"LINDA","toUsername":"BRIAN","requireSourceOoo":true}
                """)).andExpect(status().isConflict());
        api.perform(get(LOANS + "/3")).andExpect(jsonPath("$.username").value("LINDA"));
    }
}
