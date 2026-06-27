import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { Form, Input, Button, Alert, Typography, Card } from "antd";
import { PhoneOutlined, LockOutlined } from "@ant-design/icons";
import { useAuth } from "../context/AuthContext";

const { Title, Text } = Typography;

export default function Register() {
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const { register } = useAuth();
  const navigate = useNavigate();

  const onFinish = async ({ phone_number, password }) => {
    setError("");
    setLoading(true);
    try {
      await register(phone_number, password);
      navigate("/dashboard");
    } catch (err) {
      const detail =
        err.response?.data?.detail || "Registration failed. Try again.";
      setError(typeof detail === "string" ? detail : "Registration failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-green-50 to-emerald-100 p-4">
      <Card className="w-full max-w-md shadow-2xl rounded-2xl border-0">
        <div className="text-center mb-6">
          <div className="text-5xl mb-2">💳</div>
          <Title level={3} className="!mb-0 !text-emerald-800">
            Create Account
          </Title>
          <Text type="secondary">Join PesaFlow today</Text>
        </div>

        {error && (
          <Alert message={error} type="error" showIcon className="mb-4" closable onClose={() => setError("")} />
        )}

        <Form layout="vertical" onFinish={onFinish} size="large" autoComplete="off">
          <Form.Item
            name="phone_number"
            label="Phone Number"
            rules={[
              { required: true, message: "Enter your phone number" },
              { pattern: /^254\d{9}$/, message: "Format: 254712345678" },
            ]}
          >
            <Input prefix={<PhoneOutlined />} placeholder="254712345678" />
          </Form.Item>

          <Form.Item
            name="password"
            label="Password"
            rules={[
              { required: true, message: "Create a password" },
              { min: 8, message: "At least 8 characters" },
            ]}
          >
            <Input.Password prefix={<LockOutlined />} placeholder="••••••••" />
          </Form.Item>

          <Form.Item
            name="confirm"
            label="Confirm Password"
            dependencies={["password"]}
            rules={[
              { required: true, message: "Confirm your password" },
              ({ getFieldValue }) => ({
                validator(_, value) {
                  if (!value || getFieldValue("password") === value) {
                    return Promise.resolve();
                  }
                  return Promise.reject(new Error("Passwords do not match"));
                },
              }),
            ]}
          >
            <Input.Password prefix={<LockOutlined />} placeholder="••••••••" />
          </Form.Item>

          <Form.Item className="!mb-2">
            <Button type="primary" htmlType="submit" loading={loading} block className="!bg-emerald-600 !hover:bg-emerald-700 !border-emerald-600 !h-11 !rounded-lg !text-base !font-medium">
              Create Account
            </Button>
          </Form.Item>
        </Form>

        <div className="text-center mt-4">
          <Text type="secondary">
            Already have an account?{" "}
            <Link to="/login" className="!text-emerald-600 font-medium">
              Sign in
            </Link>
          </Text>
        </div>
      </Card>
    </div>
  );
}