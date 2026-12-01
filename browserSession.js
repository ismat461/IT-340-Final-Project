// Milestone 2
function showLoggedInUI() {
	var firstName = sessionStorage.getItem("first_name");
	var welcomeMessage = document.getElementById("welcomeMessage");
	var logoutBtn = document.getElementById("logoutBtn");
	// if logged in
	if (firstName) {
		welcomeMessage.textContent = "Welcome, " + firstName + "!";
		welcomeMessage.hidden = false;
		logoutBtn.hidden = false;
		// TODO: hide the register and login page links on the nav bar- ISMAT
	} else {
		welcomeMessage.textContent = "";
		welcomeMessage.hidden = true;
		logoutBtn.hidden = true;
	}
}

function register() {
	document.getElementById("registerForm").addEventListener("submit", async function(event) {
		event.preventDefault(); // Stop the page from refreshing
		var firstName = document.getElementById("firstName").value;
		var lastName = document.getElementById("lastName").value;
		var email = document.getElementById("email").value;
		var password = document.getElementById("password").value;
		var confirmPassword = document.getElementById("confirmPassword").value;
		var message = document.getElementById("message");
		
		if (password !== confirmPassword) {
		    message.textContent = "Passwords do not match.";
		    return;
		}

		try {
		    var response = await fetch(API_BASE + "/register", {
		        method: "POST",
		        headers: { "Content-Type": "application/json" },
		        body: JSON.stringify({
		            firstName: firstName,
		            lastName: lastName,
		            email: email,
		            password: password
		        })
		    });

		    var result = await response.json();
		    
		    // Message = Account created! You can now log in.
		    if (response.ok) {
		        message.textContent = result.message;
		    } else {
		        message.textContent = result.error;
		    }
		} catch (error) {
		    message.textContent = "Could not connect to the backend server.";
		}
    	});
}

function togglePassword() {
        var pwdInput = document.getElementById("password");
        pwdInput.type = (pwdInput.type === "password") ? "text" : "password";
}
//M3-This function toggles the password visibility on the register page
function toggleRegisterPasswords() {
	var inputType = document.getElementById("show-password").checked ? "text" : "password";
	document.getElementById("password").type = inputType;
	document.getElementById("confirmPassword").type = inputType;
}

function login() {
	document.getElementById("loginForm").addEventListener("submit", async function(event) {
	    event.preventDefault(); // Stop the page from refreshing
	    var email = document.getElementById("email").value;
	    var password = document.getElementById("password").value;
	    var message = document.getElementById("message");
	    
	    try {
	    	var response = await fetch(API_BASE + "/login", {
	    		method: "POST",
			headers: { "Content-Type": "application/json" },
			body: JSON.stringify({ email: email, password: password })
		});

		var result = await response.json();

		if (response.ok) {
			// Message = Login successful!
			message.textContent = result.message;
			sessionStorage.setItem("first_name", result.first_name);      
		} else {
			message.textContent = result.error;
		}
	    } catch (error) {
		    message.textContent = "Could not connect to the backend.";
	    }
    	});	      
}

function logOut() {
	sessionStorage.clear();
	window.location.href = "LoginPage.html";
}